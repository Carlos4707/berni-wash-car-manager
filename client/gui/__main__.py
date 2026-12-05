"""Point d'entrée du client graphique : ``python -m client.gui``.

Le serveur distant et la base locale ne sont pas contactés ici : ce module
initialise uniquement l'application Qt. La connexion API et la synchronisation
seront branchées par les écrans (lots suivants).
"""

from client.gui.app import creer_application, fenetre_login


def main() -> int:
    """Lance l'application avec l'écran de login (catalogue vide au démarrage)."""
    application = creer_application([])
    fenetre = fenetre_login({})
    fenetre.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
