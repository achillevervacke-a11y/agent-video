# Mon agent vidéo (version 2)

## Lancer
Actions > Fabriquer la video > Run workflow, puis choisir :

| Choix | Effet |
|---|---|
| nouvelle histoire | Veille web, puis une vidéo complète |
| nouvelle serie | Veille web, puis un épisode 1 avec vote |
| continuer une histoire | Suite de la dernière, ou du numéro indiqué (voir JOURNAL.md) |

- Pour continuer une série à vote : indique les votes OUI et NON (ou décris la suite dans « idee »).
- Pour arrêter une histoire : lance simplement une nouvelle.
- « fin » = auto : la série se termine à l'épisode 3. « non » : elle continue.
- Lundi, mercredi, vendredi : une nouvelle histoire complète, sans toucher à tes séries.

## Styles
- auto / libre (nouveau) : l'IA compose chaque scène elle-même (lieux, personnages, actions, caméra, objets inventés).
- ville, maison, ecole, foret, atelier : ancien moteur à plans fixes.
- « scenario » = noel : fabrique la vidéo de Noël déjà écrite.
- Les expressions à la mode sont dans tendances.txt : change-les quand elles sont passées.

## Limites
- La veille lit les titres YouTube (secret YOUTUBE_API_KEY, clé « YouTube Data API v3 ») ; elle ne regarde pas les vidéos. Les pages trouvées sont listées dans legende.txt.
- Regarde chaque vidéo en entier avant de la publier.
