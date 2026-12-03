# tri-mails

Un petit outil qui trie ta boîte Gmail et te prépare des brouillons de réponse avec Claude.

**Il n'envoie jamais rien.** Il pose des libellés sur tes mails et crée des brouillons que tu relis et envoies toi-même.

## Ce qu'il fait

Pour chaque mail non lu (20 au maximum par passage, réglable) :

1. Il le classe dans une catégorie (Prospect, Client, Administratif, Partenariat, Newsletter, Autre) et pose le libellé Gmail `IA/<catégorie>`.
2. Il marque comme « Important » les mails urgents.
3. Si une réponse est utile, il rédige un brouillon dans le fil de discussion. Quand une information lui manque (un prix, une date), il écrit `[À COMPLÉTER : …]` au lieu d'inventer.
4. Il pose le libellé `IA/Traité` pour ne pas traiter deux fois le même mail.

Il ne propose pas de réponse aux newsletters, aux adresses `no-reply` ni aux catégories que tu exclus dans la configuration. Il ne marque pas les mails comme lus.

## Installation

Il faut Python 3.10 ou plus récent.

```bash
git clone https://github.com/karol2508/tri-mails.git
cd tri-mails
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp config.example.yaml config.yaml
```

Ouvre ensuite `config.yaml` et remplis ta présentation, ta signature et tes catégories.

### 1. Accès à Gmail (Google Cloud, gratuit)

1. Va sur https://console.cloud.google.com et crée un projet (par exemple « tri-mails »).
2. Dans « API et services » > « Bibliothèque », active **Gmail API**.
3. Dans « Écran de consentement OAuth » (ou « Google Auth Platform »), choisis le type **Externe**, remplis le nom de l'application et ton adresse, puis ajoute ton adresse Gmail dans **Utilisateurs test**.
4. Dans « Identifiants », crée un **ID client OAuth** de type **Application de bureau**.
5. Télécharge le fichier JSON, renomme-le `credentials.json` et place-le dans le dossier `tri-mails`.

Au premier lancement, une page Google s'ouvre pour autoriser l'accès. Comme l'application n'est pas vérifiée par Google, un avertissement s'affiche : clique sur « Paramètres avancés » puis « Accéder à tri-mails ». Un fichier `token.json` est alors créé.

Tant que l'application reste en mode « Test », Google fait expirer l'autorisation au bout de 7 jours : il suffit alors de supprimer `token.json` et de relancer.

### 2. Accès à Claude (payant à l'usage)

Le plus simple est de se connecter avec l'outil `ant` :

```bash
ant auth login
```

Sinon, crée une clé sur https://platform.claude.com, puis :

```bash
export ANTHROPIC_API_KEY="ta-clé"          # Windows PowerShell : $env:ANTHROPIC_API_KEY="ta-clé"
```

Chaque mail analysé coûte quelques fractions de centime à quelques centimes selon sa longueur. Le modèle se règle dans `config.yaml` : `claude-haiku-5-5` coûte beaucoup moins cher que `claude-opus-5-5`, avec des brouillons moins fins.

## Utilisation

Commence par un essai, qui n'écrit rien dans Gmail :

```bash
python tri_mails.py --essai --max 5
```

Puis lance-le pour de vrai :

```bash
python tri_mails.py
```

Les brouillons se trouvent dans le dossier « Brouillons » de Gmail, et chaque mail trié porte son libellé `IA/…`.

Pour le lancer automatiquement, ajoute-le au Planificateur de tâches (Windows) ou à `cron` (Mac, Linux), par exemple toutes les heures.

## Sécurité

`credentials.json`, `token.json` et `config.yaml` restent sur ton ordinateur : ils sont exclus de Git par `.gitignore`. Ne les publie jamais, ils donnent accès à ta boîte mail.

Le contenu des mails est envoyé à l'API Claude pour être analysé.

## Tests

Les tests simulent Gmail et Claude, ils ne demandent aucune clé :

```bash
python -m unittest discover tests
```
