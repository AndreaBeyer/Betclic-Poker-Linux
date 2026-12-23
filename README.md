# Betclic Poker Linux

Lanceur **non officiel** et expérimental pour **Linux (x86-64)**. Le paquet .deb vise les distributions récentes basées sur Debian ou Ubuntu qui fournissent ses dépendances. Le parcours de lancement a été testé sur Debian 13 ; les autres distributions n’ont pas été vérifiées. Il ouvre le client Windows de Betclic Poker avec un Wine dédié. Ce n’est ni un portage natif, ni un projet de Betclic ; ni le client ni ses polices ne sont distribués ici.

## Installation

1. Téléchargez le paquet Linux .deb depuis les [releases GitHub](https://github.com/AndreaBeyer/Betclic-Poker-Linux/releases/latest).
2. Ouvrez le fichier .deb avec votre gestionnaire de paquets, ou installez-le avec : **sudo apt install ./betclic-poker-linux_0.1.9_amd64.deb**.
3. Lancez **Betclic Poker (non officiel)** dans le menu. Cliquez sur **Télécharger Betclic**. Le lanceur récupère le paquet Windows .msix depuis le serveur de Betclic, extrait le .exe et ses fichiers, et prépare un Wine privé. Aucune installation système de Wine n'est nécessaire. Une connexion Internet est nécessaire au premier démarrage.

Au premier lancement réussi, le raccourci récupère l’icône présente dans le client officiel téléchargé. Avant téléchargement, une icône générique de cartes est utilisée. Le paquet Linux ne contient pas l’icône officielle.
La fenêtre du client est rattachée au même raccourci dans le dock GNOME. À l’ouverture, le lanceur demande une seule fois au gestionnaire de fenêtres d’afficher le client au premier plan, sans modifier les préférences globales.

Les démarrages suivants réutilisent les fichiers locaux. Aucun basculement automatique vers votre Wine habituel.

### Mise à jour du client
Au démarrage depuis le menu, le lanceur compare la version du client installé avec celle du manifeste officiel, en ne lisant que de petites portions du paquet. Si une version plus récente est disponible, il propose **Retélécharger** ou **Annuler**. Aucun téléchargement complet n’est lancé sans accord. Si cette vérification est impossible, le lancement habituel reste disponible. Cette vérification ne garantit pas la disponibilité d’une mise à jour interne qui n’aurait pas encore été publiée sur le serveur officiel.

### Si une mise à jour du client pose problème

Si Betclic demande une mise à jour ou si le client ne démarre plus après une mise à jour, fermez complètement **Betclic Poker**. Faites ensuite un clic droit sur l’icône du lanceur **Betclic Poker (non officiel)** dans le menu des applications ou dans le dock, puis choisissez **Retélécharger le client Betclic**. Le lanceur récupère à nouveau le client Windows officiel depuis Betclic. Vous pouvez aussi lancer `betclic-poker-linux --update-client` dans un terminal.

Après un plantage, relancez Betclic normalement. Le lanceur nettoie sa propre session Wine sans fermer celles d’autres applications. Il conserve le client installé et son profil.

## Police, données et limites

- Pour corriger le rendu du texte, le lanceur génère la variante **Medium non condensée** à partir de la police présente dans la copie téléchargée. Elle n’est pas incluse dans la release et ne change ni les polices Linux ni le fichier .exe. En cas de problème de rendu : **betclic-poker-linux --update-client --no-font-fix**.
- Le Wine privé, le client et le journal launch.log se trouvent dans **~/.local/share/betclic-poker-linux/** (ou sous XDG_DATA_HOME). Désinstaller le paquet .deb ne supprime pas ce dossier.
- Le lanceur ne gère ni compte, ni identifiants, ni mise. Il n'intervient pas dans les mécanismes de sécurité du client. Ne publiez pas de logs ni de données de profil personnels.
- C’est un prototype : une mise à jour du client Betclic peut modifier sa compatibilité.

## Sources et licences

- Client : [page Poker de Betclic](https://www.betclic.fr/poker/) ; le .msix est téléchargé directement depuis le serveur référencé par cette page.
- Moteur : [Kron4ek Wine Builds 11.0, x86-64 WoW64](https://github.com/Kron4ek/Wine-Builds/releases/tag/11.0). Le fichier est récupéré séparément, depuis ce projet, et son SHA-256 est vérifié avant extraction. [Sources de Wine](https://gitlab.winehq.org/wine/wine/-/tree/wine-11.0) ([LGPL](https://github.com/wine-mirror/wine/blob/wine-11.0/LICENSE)).
- [Licence MIT](LICENSE) pour le lanceur uniquement. Les marques et le client appartiennent à leurs titulaires.

## English

Unofficial proof of concept for Linux (x86-64), targeting recent Debian- and Ubuntu-based distributions with compatible dependencies. Tested on Debian 13; other distributions have not been verified. Install the .deb, open **Betclic Poker (non officiel)** and click **Télécharger Betclic**. The launcher downloads the official Windows package directly from Betclic and a checksum-pinned private Wine runtime. It does not install system Wine. Neither third-party binary is shipped in this repository. Login and live play were not tested. On startup the launcher requests foreground activation once, respecting the window manager’s focus policy.

On normal graphical startup, the launcher checks the installed version against the official MSIX manifest using small HTTP range requests. A newer version triggers a redownload-or-cancel prompt; a failed check does not block the normal launch. It will not detect updates that have not yet been published in the official package.

If a Betclic client update causes trouble, close **Betclic Poker** completely. Right-click the **Betclic Poker (non officiel)** launcher icon in the applications menu or dock, then choose **Retélécharger le client Betclic** (redownload the Betclic client). The launcher downloads a fresh copy of the official Windows client directly from Betclic. From a terminal, you can also run `betclic-poker-linux --update-client`.

After a crash, reopen Betclic normally. The launcher cleans up its own Wine session without stopping other applications. Your installed client and profile are kept.
