# Betclic Poker Linux

Lanceur **non officiel** et expérimental pour **Debian 13, amd64**. Il ouvre le client Windows de Betclic Poker avec un Wine dédié. Ce n’est ni un portage natif, ni un projet de Betclic ; ni le client ni ses polices ne sont distribués ici.

## Installation

1. Téléchargez le paquet Debian depuis les [releases GitHub](https://github.com/AndreaBeyer/Betclic-Poker-Linux/releases/latest).
2. Ouvrez le fichier .deb avec votre gestionnaire de paquets, ou installez-le avec : **sudo apt install ./betclic-poker-linux_0.1.1_amd64.deb**.
3. Lancez **Betclic Poker (non officiel)** dans le menu. Cliquez sur **Télécharger Betclic**. Le lanceur récupère le paquet Windows .msix depuis le serveur de Betclic, extrait le .exe et ses fichiers, et prépare un Wine privé. Aucune installation système de Wine n'est nécessaire. Une connexion Internet est nécessaire au premier démarrage.

Les démarrages suivants réutilisent les fichiers locaux. Si Betclic demande une nouvelle version, fermez le client, puis utilisez **Retélécharger le client Betclic** dans les actions du raccourci (ou **betclic-poker-linux --update-client**). Aucun basculement automatique vers votre Wine habituel.

## Police, données et limites

- Pour corriger le rendu du texte, le lanceur génère une variante **Medium** à partir de la police présente dans la copie téléchargée. Elle n’est pas incluse dans la release et ne change ni les polices Linux ni le fichier .exe. En cas de problème de rendu : **betclic-poker-linux --update-client --no-font-fix**.
- Le Wine privé, le client et le journal launch.log se trouvent dans **~/.local/share/betclic-poker-linux/** (ou sous XDG_DATA_HOME). Désinstaller le paquet Debian ne supprime pas ce dossier.
- Le lanceur ne gère ni compte, ni identifiants, ni mise. Il n'intervient pas dans les mécanismes de sécurité du client. Ne publiez pas de logs ni de données de profil personnels.
- C’est un prototype : une mise à jour du client Betclic peut modifier sa compatibilité. Le fonctionnement avec un compte réel et les parties n’ont pas été testés.

## Sources et licences

- Client : [page Poker de Betclic](https://www.betclic.fr/poker/) ; le .msix est téléchargé directement depuis le serveur référencé par cette page.
- Moteur : [Kron4ek Wine Builds 11.0, amd64 WoW64](https://github.com/Kron4ek/Wine-Builds/releases/tag/11.0). Le fichier est récupéré séparément, depuis ce projet, et son SHA-256 est vérifié avant extraction. [Sources de Wine](https://gitlab.winehq.org/wine/wine/-/tree/wine-11.0) ([LGPL](https://github.com/wine-mirror/wine/blob/wine-11.0/LICENSE)).
- [Licence MIT](LICENSE) pour le lanceur uniquement. Les marques et le client appartiennent à leurs titulaires.

## English

Unofficial proof of concept for Debian 13 (amd64). Install the .deb, open **Betclic Poker (non officiel)** and click **Télécharger Betclic**. The launcher downloads the official Windows package directly from Betclic and a checksum-pinned private Wine runtime. It does not install system Wine. Neither third-party binary is shipped in this repository. Login and live play were not tested.
