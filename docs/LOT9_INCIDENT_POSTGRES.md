# Incident PostgreSQL — 2026-12-04 / 05 (Lot 9)

**Statut : BLOQUANT pour la validation finale du lot 9.**
**Signalé le 2026-12-04 23:50 CAT, toujours actif le 2026-12-05.**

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

**Espace disque :** `/dev/sda3` 236 G, 29 G libres (88 % utilisé) — ce n'est pas une
saturation disque globale. Le quota tmpfs utilisateur est de 3 Go avec 24 Mo utilisés.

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

1. Lire la vraie cause (la trace de systemd est tronquée au moment de la redirection) :
   ```bash
   sudo tail -100 /var/lib/pgsql/data/log/postgresql-*.log
   ```

2. Tenter un démarrage manuel pour voir l'erreur en direct :
   ```bash
   sudo -u postgres /usr/bin/postgres -D /var/lib/pgsql/data
   ```

3. Selon le message :
   - Si PostgreSQL indique un WAL corrompu ou un checkpoint invalide, **sauvegarder
     d'abord** le répertoire de données :
     ```bash
     sudo cp -a /var/lib/pgsql/data /var/lib/pgsql/data.backup-20261205
     ```
     Puis seulement si le diagnostic le confirme :
     ```bash
     sudo -u postgres /usr/bin/pg_resetwal -D /var/lib/pgsql/data
     sudo systemctl restart postgresql
     ```
   - Si le message est un problème de droits/fichier temporaire, corriger le
     propriétaire (`chown -R postgres:postgres /var/lib/pgsql/data`) puis redémarrer.
   - En dernier recours, restaurer depuis une sauvegarde antérieure au 2026-12-04.

4. Vérifier le rétablissement :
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
