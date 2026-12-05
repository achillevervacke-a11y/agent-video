# Mon agent vidéo (version 1)
À faire sur un ordinateur, une seule fois.

1. Crée un compte sur github.com, puis un dépôt **privé** nommé `agent-video`.
2. Dans le dépôt : "Add file" > "Upload files". Dépose moteur.html, agent.py, consignes.txt, Poppins-Bold.ttf, LISEZMOI.md. Valide ("Commit changes").
3. "Add file" > "Create new file". Nom : `.github/workflows/video.yml`. Colle le contenu du fichier video.yml. Valide.
4. Sur aistudio.google.com, crée une clé API (offre gratuite). N'ajoute pas de carte bancaire.
5. Dans GitHub : Settings > Secrets and variables > Actions > New repository secret.
   Nom : `GEMINI_API_KEY`. Valeur : ta clé. Ne la mets jamais dans un fichier et ne l'envoie à personne.
6. Onglet "Actions" > "Fabriquer la video" > "Run workflow".
7. Quand c'est vert, ouvre l'exécution et télécharge "video" (un zip avec la vidéo et la légende).

## Ensuite
- L'agent tourne lundi, mercredi et vendredi matin, ordinateur éteint.
- Cycle : 3 histoires complètes, puis une trilogie.
- Épisodes 2 et 3 : "Run workflow" en indiquant les nombres de OUI et de NON. Sans votes, il attend.
- Tu regardes la vidéo en entier avant de la publier toi-même.
- Pour changer le ton : modifie consignes.txt.

## Limites
- Un seul univers pour l'instant (la maison la nuit) et une seule voix de narrateur.
- Les appels à Gemini n'ont pas encore été testés en vrai. En cas d'échec (croix rouge), copie le message d'erreur à Claude.
- Quotas gratuits et noms de modèles peuvent changer. Les textes envoyés à l'offre gratuite servent à Google pour améliorer ses produits.
