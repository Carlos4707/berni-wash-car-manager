# Incident PostgreSQL — 2026-12-04 / 05 (Lot 9)

**Statut : ✅ RÉSOLU le 2026-12-05 — lot 9 validé (192 passed).**
**Signalé le 2026-12-04 23:50 CAT, réparé le 2026-12-05 01:26 CAT.**

## Résolution effective

La cause n'était ni un quota, ni un disque plein global, ni une corruption WAL,
ni un `postmaster.pid` obsolète : c'était **986 bases `tenant_*` résiduelles**
(créées par les tests) qui saturaient l'allocation du répertoire `base/` sur un
btrfs, provoquant un `ENOSPC` artificial lors des renommages de fichiers.

Procédure appliquée avec succès (par l'administrateur de la machine) :

1. `sudo systemctl stop postgresql`
2. Suppression des répertoires `base/<oid>` orphelins (sauf `4` et `5`) —
   **attention : cette étape a aussi supprimé `base/1` (`template1`) et
   `base/16388` (`berniwash_manager`), il a fallu les recréer ensuite**.
3. `sudo systemctl start postgresql`
4. `DROP DATABASE ... WITH (FORCE)` pour les 982 entrées restantes dans
   `pg_database` (générées via `SELECT ... FROM pg_database WHERE datname LIKE
   'tenant_%'` puis `psql -f`).
5. `DROP DATABASE berniwash_manager` puis `CREATE DATABASE berniwash_manager`.
6. Restauration de `template1` : `cp -a base/4 base/1` après arrêt du serveur.
7. `GRANT ALL ON SCHEMA public TO berniwash_app;` et
   `ALTER SCHEMA public OWNER TO berniwash_app;` **dans `berniwash_manager`**
   (pas dans `postgres`, sinon l'erreur `droit refusé pour le schéma public`
   persiste).
8. Suite complète : **192 passed, 6 warnings en 483,43 s (exit 0)**.

⚠️ **Le piège se reproduit** : la suite verte a laissé 156 nouvelles bases
`tenant_*`. Nettoyage manuel à prévoir avant la prochaine suite (voir `CLAUDE.md`
§5).

## Symptôme

```
$ pg_isready -h 127.0.0.1 -p 5432
127.0.0.1:5432 - pas de réponse

$ systemctl status postgresql.service
× postgresql.service - PostgreSQL database server
  Active: failed (Result: exit-code) since Fri 2026-12-04 23:50:18 CAT
  Process: 10277 ExecStart=/usr/bin/postgres -D "${PGDATA}" (code=exited, status=1/FAILURE)
```

Toute la suite de tests échoue avec :
`psycopg.OperationalError: connection failed ... FATAL: le système de bases de données est en cours de restauration`
(ou `Connection refused`). Ce sont des **erreurs d'infrastructure, pas des assertions**.

## Cause probable

Stack trace dans `journalctl -u postgresql` :

```
#3  errfinish (postgres)
#4  durable_rename (postgres)
#5  CheckPointReplicationOrigin (postgres)
#6  CheckPointGuts (postgres)
#7  CreateCheckPoint (postgres)
#8  CheckpointerMain (postgres)
```

Le checkpointer a avorté pendant un `durable_rename` (renommage atomique d'un fichier
de checkpoint/WAL). Contexte : plusieurs exécutions de la suite pytest ont été tuées
par SIGTERM pendant des transactions (timeouts du harness), et le service a reçu des
SIGKILL/SIGABRT successifs (drop-in systemd `10-timeout-abort.conf`). Le redémarrage
échoue depuis, vraisemblablement sur un état de checkpoint/WAL incohérent.

**Espace disque (diagnostic du 2026-12-05) :**
- `df -h /var/lib/pgsql/data` → `/dev/sda3` 236 G, 29 G libres (88 % utilisé) ;
- `df -i` → 0 inodes affichés (btrfs) ;
- `sudo -u postgres quota -s` → « aucun » quota pour l'utilisateur postgres ;
- `sudo findmnt -T /var/lib/pgsql/data` → **btrfs**, `/dev/sda3[/root]`,
  options `rw,relatime,seclabel,compress=zstd:1,ssd,discard=async,space_cache=v2,subvolid=256,subvol=/root` ;
- `sudo touch /var/lib/pgsql/data/.test_ecriture` → **ECRITURE OK**.

Donc : ni quota, ni disque plein global, ni filesystem en lecture seule, ni
`postmaster.pid` obsolète. Le `ENOSPC` de PostgreSQL sur un renommage de 524 octets
vient très probablement d'une **saturation des métadonnées btrfs** (les `df`
classiques mesurent les données, pas les métadonnées). À confirmer avec
`sudo btrfs filesystem usage /var/lib/pgsql/data`. Les ~1000 bases `tenant_*`
créées par les tests du 2026-12-04 sont la cause la plus probable (piège déjà
documenté dans `CLAUDE.md` §5).

## Ce qui a été fait de notre côté

- Aucune donnée de production n'a été touchée ; seules les bases de test `tenant_*` et
  la base centrale de test sont concernées.
- Aucune commande destructive (`pg_resetwal`, suppression de WAL, `rm -rf`) n'a été
  lancée : l'accès à `/var/lib/pgsql/data` est interdit à l'utilisateur `charles`
  (`drwx------ postgres postgres`), et nous n'avons pas le mot de passe sudo.
- Les fichiers de test ont été réorganisés pour que la tranche 4 client-only fonctionne
  sans PostgreSQL : `tests/test_lot9_hors_ligne.py` (5 tests PASS en 2,5 s) et
  `tests/test_lot9_reconnexion_pg.py` (1 test d'intégration, en attente du serveur).

## Commandes à exécuter par un administrateur (sudo)

### Étape 1 — Lire la vraie cause (impératif)

Le `journalctl -u postgresql` ne contient que la redirection des traces vers
`pgdata/log/` : il ne dit **pas** pourquoi `postgres` sort avec code 1.
La cause est dans le fichier de log réel. **Sous zsh, citer le chemin** (le
wildcard non cité échoue avec `no matches found`) :

```bash
sudo ls -lt /var/lib/pgsql/data/log/
sudo tail -60 /var/lib/pgsql/data/log/postgresql-Sat.log
sudo tail -60 /var/lib/pgsql/data/log/postgresql-Fri.log
```

> Observation du 2026-12-05 00:17 : `sudo -u postgres /usr/bin/postgres -D
> /var/lib/pgsql/data` démarre **sans message FATAL** (seule la redirection des
> traces est affichée). Le moteur lui-même est donc sain : le problème vient du
> `postmaster.pid` obsolète laissé par les SIGKILL ou de la séquence systemd.
> Chercher en priorité `FATAL: lock file "postmaster.pid" already exists`.

Rechercher notamment : `could not rename file "pg_replorigin"`, `invalid checkpoint`,
`could not open file "pg_wal/..."`, `lock file "postmaster.pid" already exists`,
`requested timeline ... is not a child of this server's history`.

### Étape 2 — Tenter un démarrage manuel (erreur en direct)

```bash
sudo -u postgres /usr/bin/postgres -D /var/lib/pgsql/data
```

Le message affiché juste avant la sortie est le vrai diagnostic. Couper avec Ctrl-C.

### Étape 2bis — Correctifs non destructifs à essayer AVANT pg_resetwal

Le stack trace du 04/12 pointe sur `CheckPointReplicationOrigin` → `durable_rename`.
Après des SIGKILL, ce sont souvent des fichiers temporaires/pids obsolètes :

```bash
# 1. Sauvegarde (toujours)
sudo cp -a /var/lib/pgsql/data /var/lib/pgsql/data.backup-20261205

# 2. Fichier PID obsolète (si le message dit "lock file already exists")
sudo -u postgres rm -f /var/lib/pgsql/data/postmaster.pid

# 3. Fichiers temporaires de checkpoint laissés par le crash
sudo -u postgres bash -c 'ls -la /var/lib/pgsql/data/pg_wal/ | grep -E "\.tmp$|pg_temp"'

# 4. Droits (si le message est un refus d'accès)
sudo chown -R postgres:postgres /var/lib/pgsql/data
sudo chmod 700 /var/lib/pgsql/data

# 5. Redémarrage
sudo systemctl restart postgresql
pg_isready -h 127.0.0.1 -p 5432
```

### Étape 3 — Seulement si l'étape 2bis échoue

Si (et seulement si) le log confirme un WAL corrompu ou un checkpoint invalide,
après la sauvegarde faite à l'étape 2bis :

```bash
sudo -u postgres /usr/bin/pg_resetwal -D /var/lib/pgsql/data
sudo systemctl restart postgresql
```

En dernier recours, restaurer depuis une sauvegarde antérieure au 2026-12-04.

### Étape 4 — Vérifier le rétablissement

```bash
pg_isready -h 127.0.0.1 -p 5432
# doit répondre : 127.0.0.1:5432 - accepting connections
```

## Validation finale à exécuter après rétablissement

```bash
cd /home/charles/Projets_Python/Berni_wash_car_manager
RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client
.venv/bin/python -m pytest -q --tb=short
```

Attendu : **187 passed** (156 baseline + 31 tests lot 9), 5 warnings.
Ne pas annoncer le lot 9 terminé sans cette sortie réelle.

> Note : `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache` contourne une erreur
> « No space left on device » du cache Ruff dans le répertoire du projet
> (montage du harness), sans rapport avec PostgreSQL.
