# Atelier 04 : Durcir l'image et l'exécution d'un conteneur Docker

### Objectifs Pédagogiques :
* **Retrouver**, comme un attaquant, les secrets laissés dans une image : variable `ENV`, fichier copié, fichier « supprimé ».
* **Construire** une image durcie : base minimale, build multi-étapes, utilisateur non-root, secret de build, `.dockerignore`.
* **Lancer** le conteneur avec les bonnes options : lecture seule, sans capabilities, limites, port sur la boucle locale.

> Programme Dawan CYB102776-F : Module 2 « Sécuriser les images, registres et exécutions Docker » · Objectif 2 · Durée : 65 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Tout est donné :** le Dockerfile durci est fourni (`Dockerfile.durci`). Vous le lisez, vous le construisez, vous comparez.
* Les secrets de cet atelier sont **factices** (`FAUX-…`).

</div>

---

## Contexte Métier

Une petite API de l'Université Horizon est livrée avec un Dockerfile écrit « pour que ça marche » : image complète, clé d'API dans `ENV`, `COPY . .`, et un jeton « supprimé » après usage. Un prestataire a reçu l'image pour un test. Que peut-il en tirer ?

| Le Dockerfile de départ | Le risque |
| :--- | :--- |
| `FROM python:3` | une image d'un gigaoctet : des centaines de paquets inutiles, autant de failles |
| `ENV API_KEY=…` | la clé est lisible par quiconque tire l'image |
| `COPY . .` | le `.env` du développeur part dans l'image |
| `RUN rm jeton-prive.txt` | le fichier reste dans la couche précédente |
| pas de `USER` | l'application tourne en root |

---

## Étape 0 : Préparer le dossier (2 min)

**Terminal `lab`**

```bash
# Copie l'application de démonstration et crée son .env (valeurs factices)
cp -r ~/formation/ateliers/04-Durcir-Image-Execution-Docker/starter ~/atelier04 && cd ~/atelier04
cp env.demo .env && ls -a
```

---

## Exercice 1 : Attaquer l'image de départ (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Tout ce qui entre dans une couche **y reste**, même si une instruction suivante le supprime.
* Une image est un **fichier qu'on peut ouvrir** : qui la tire peut lire tout son contenu.

</div>

**À faire :** construisez l'image de départ (une à deux minutes), puis mesurez-la.

**Terminal `lab`**

```bash
# Le Dockerfile de départ, puis sa construction
cat Dockerfile
docker build -t atelier04/app:avant .
# Sa taille, ses remarques hadolint, ses failles graves
docker images atelier04/app
hadolint Dockerfile
trivy image -q --scanners vuln --severity HIGH,CRITICAL atelier04/app:avant | grep "^Total"
```

**À faire :** lisez les secrets comme le ferait le prestataire.

**Terminal `lab`**

```bash
# La clé d'API, en clair dans les métadonnées
docker inspect --format '{{json .Config.Env}}' atelier04/app:avant | jq
# L'historique de construction : chaque instruction
docker history --no-trunc --format '{{.CreatedBy}}' atelier04/app:avant | head -6
# L'utilisateur, et le .env embarqué par COPY . .
docker run --rm atelier04/app:avant sh -c 'whoami; cat /app/.env'
```

**À faire :** retrouvez le jeton « supprimé » dans les couches de l'image.

**Terminal `lab`**

```bash
# Exporte l'image dans un dossier à part, et l'ouvre
mkdir -p ~/fouille04 && cd ~/fouille04 && docker save atelier04/app:avant | tar -x
# Cherche le jeton dans chaque couche, et l'affiche
for c in $(jq -r '.[0].Layers[]' manifest.json); do tar -xOf "$c" app/jeton-prive.txt 2>/dev/null; done
cd ~/atelier04
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
atelier04/app:avant   …   1.72GB
Total: 4xx (HIGH: 48x, CRITICAL: …)    ← plusieurs centaines
  "API_KEY=FAUX-cle-api-demo-0000"
root
DB_PASSWORD=FAUX-mot-de-passe-demo-0000
FAUX-JETON-DEPOT-PRIVE-demo-0000
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Un secret est entré dans une image publiée. Suffit-il de reconstruire l'image sans lui ? Que faut-il faire d'abord ?
2. Combien de failles graves venaient de paquets dont l'application n'a pas besoin ?

</div>

---

## Exercice 2 : Construire l'image durcie (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Le **build multi-étapes** sépare la construction (outils, jeton) de l'exécution (le strict nécessaire).
* Un **secret de build** (`--mount=type=secret`) n'existe que le temps d'une instruction : il n'entre dans aucune couche.

</div>

**À faire :** lisez le Dockerfile durci et le `.dockerignore`, puis installez-les.

**Terminal `lab`**

```bash
# Le Dockerfile durci, commenté
cat Dockerfile.durci
# Les fichiers qui ne doivent jamais partir vers Docker
cat dockerignore.durci
cp dockerignore.durci .dockerignore
```

| Dans `Dockerfile.durci` | Ce que ça protège |
| :--- | :--- |
| `FROM python:3.13-alpine3.22`, deux fois | une base minimale et épinglée : moins de paquets, moins de failles |
| `AS build` puis `COPY --from=build` | seul l'environnement Python construit passe dans l'image finale |
| `RUN --mount=type=secret,id=jeton` | le jeton sert à l'installation sans être écrit dans une couche |
| `apk upgrade` | les correctifs publiés depuis la sortie de l'image de base |
| `COPY app.py .` | on copie un fichier précis, pas tout le dossier |
| `USER 10001:10001` | l'application ne tourne plus en root |
| `HEALTHCHECK`, `ENTRYPOINT` en JSON | santé surveillée, serveur de production (gunicorn) |

**À faire :** construisez l'image en passant le jeton comme secret de build, puis vérifiez.

**Terminal `lab`**

```bash
# Construit l'image ; --secret monte le jeton pendant le seul RUN qui le demande
docker build -f Dockerfile.durci --secret id=jeton,src=jeton-prive.txt -t atelier04/app:apres .
# Plus de remarques hadolint
hadolint Dockerfile.durci && echo "hadolint : aucune remarque"
# Contenu de /app, utilisateur, et le jeton est-il quelque part ?
docker run --rm --entrypoint sh atelier04/app:apres -c 'ls -A /app; id; find / -name "jeton*" 2>/dev/null; echo "fin de la recherche"'
# Comparaison : taille, utilisateur par défaut, failles graves
docker images atelier04/app
docker inspect --format '{{.Config.User}}' atelier04/app:avant atelier04/app:apres
trivy image -q --scanners vuln --severity HIGH,CRITICAL atelier04/app:apres | grep "^Total"
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
hadolint : aucune remarque
app.py
uid=10001(app) gid=10001(app) groups=10001(app)
fin de la recherche
atelier04/app:apres   …   111MB
atelier04/app:avant   …   1.72GB

10001:10001
Total: 1 (HIGH: 1, CRITICAL: 0)     ← ou aucune ligne « Total » s'il ne reste aucune faille
```

Le nombre exact varie avec la base de Trivy du jour : il passe de plusieurs centaines à presque rien.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Notez le tableau avant / après : taille, utilisateur, failles graves, secrets trouvés.
2. Dans vos propres Dockerfiles, quelle ligne de ce tableau manque le plus souvent ?

</div>

---

## Exercice 3 : Durcir l'exécution (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Une bonne image ne suffit pas : les **options de lancement** décident de ce que peut faire un conteneur compromis.
* Un secret d'exécution se passe par un **fichier monté**, pas par une variable d'environnement.

</div>

**À faire :** lancez l'image de départ comme l'équipe le fait aujourd'hui.

**Terminal `lab`**

```bash
# Lancement « par défaut »
docker run -d --name app-avant -p 8081:8000 atelier04/app:avant
# Adresse d'écoute, utilisateur, capabilities, et le code est-il modifiable ?
ss -tln | grep 8081
docker exec app-avant sh -c 'id; grep CapEff /proc/1/status; echo "# modifié" >> /app/app.py && echo "app.py modifiable"'
docker rm -f app-avant
```

**À faire :** préparez le secret d'exécution (factice), puis lancez l'image durcie avec toutes les protections.

**Terminal `lab`**

```bash
# Le secret dans un fichier hors de l'image, lisible par l'UID 10001 seul
mkdir -p secrets && echo "FAUX-cle-api-runtime-0000" > secrets/cle_api
sudo chown 10001:10001 secrets/cle_api && sudo chmod 400 secrets/cle_api
# Lancement durci
docker run -d --name app-durcie \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges \
  --user 10001:10001 \
  --memory 128m --cpus 0.5 --pids-limit 64 \
  -p 127.0.0.1:8081:8000 \
  -v ~/atelier04/secrets/cle_api:/run/secrets/cle_api:ro -e API_KEY_FILE=/run/secrets/cle_api \
  atelier04/app:apres
```

| Option | Ce qu'elle empêche |
| :--- | :--- |
| `--read-only` + `--tmpfs /tmp` | modifier le code ou déposer un outil ; seul `/tmp` est inscriptible, sans exécution |
| `--cap-drop ALL`, `no-new-privileges` | utiliser les pouvoirs de root, ou en regagner par un programme `setuid` |
| `--user 10001:10001` | tourner en root, même si l'image l'oubliait |
| `--memory`, `--cpus`, `--pids-limit` | affamer la machine (minage, fork bomb) |
| `-p 127.0.0.1:…` | exposer l'API au réseau |
| `-v …:ro` + `API_KEY_FILE` | lire la clé avec `docker inspect` ou dans `env` |

**À faire :** vérifiez que l'application fonctionne et que chaque protection tient.

**Terminal `lab`**

```bash
# Laisse 3 secondes à gunicorn pour démarrer ; l'application répond, sous l'UID 10001, et a reçu sa clé
sleep 3; curl -s 127.0.0.1:8081/; echo
# Écoute sur la boucle locale seulement
ss -tln | grep 8081
# Aucune capability, code non modifiable, /tmp inscriptible
docker exec app-durcie sh -c 'grep -E "CapEff|NoNewPrivs" /proc/1/status; echo x >> /app/app.py; echo ok > /tmp/essai && echo "/tmp inscriptible"'
# La clé n'apparaît pas dans les variables
docker inspect --format '{{json .Config.Env}}' app-durcie | jq
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
{"cle_api_configuree":true,"service":"atelier04-api","uid":10001}
LISTEN 0      4096       127.0.0.1:8081      0.0.0.0:*
CapEff:	0000000000000000
NoNewPrivs:	1
sh: can't create /app/app.py: Permission denied
/tmp inscriptible
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Dans Kubernetes, ces options deviennent le `securityContext` et les `resources` d'un pod. Lesquelles avez-vous déjà en production ?

</div>

---

## À retenir

* Un secret entré dans une couche **y reste** : on le **révoque**, puis on reconstruit.
* Image durcie : base minimale **épinglée**, multi-étapes, `COPY` précis, `.dockerignore`, **`USER` non-root**, secrets de build.
* Exécution durcie : lecture seule, `--cap-drop ALL`, `no-new-privileges`, limites, port sur `127.0.0.1`, secret par **fichier**.

L'Atelier 05 applique la même démarche au vrai backend du Campus, puis ajoute un registre privé et une politique d'analyse.

---

## Critères de Validation (Checklist)

- [ ] Vous avez retrouvé la clé, le `.env` et le jeton « supprimé » dans l'image de départ.
- [ ] `atelier04/app:apres` tourne en `10001`, ne contient pas le jeton, et `hadolint` ne dit rien.
- [ ] `app-durcie` répond sur `127.0.0.1:8081` avec `CapEff: 0000000000000000`.
- [ ] Le tableau avant / après est rempli.

---

## Nettoyage

**Terminal `lab`**

```bash
# Conteneur, images, dossiers (le secret appartient à l'UID 10001 : sudo)
docker rm -f app-durcie
docker rmi atelier04/app:avant atelier04/app:apres
cd ~ && sudo rm -rf ~/atelier04 ~/fouille04
```
