# Atelier 01 : Rappels Docker par la pratique

### Objectifs Pédagogiques :
* **Constater** qu'un conteneur est un processus de l'hôte, isolé mais qui partage le même noyau.
* **Limiter** ce qu'il consomme (cgroups) et ce qu'il peut faire (capabilities).
* **Relier** une image à ses couches, et un conteneur à sa couche d'écriture.
* **Repérer** deux risques de l'hôte Docker : un port publié sur toutes les interfaces, et le socket Docker.

> Programme Dawan CYB102776-F : rappels demandés par les stagiaires, prérequis des modules 1 et 2 · Durée : 65 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab` (Atelier 00). Ouvrez un terminal avec `ssh lab`, depuis CloudShell ou depuis votre PC.
* **Tout est donné :** lancez les blocs tels quels et observez. Chaque exercice se termine par une ou deux questions.
* Le libellé en gras au-dessus de chaque bloc indique où taper : ici, toujours **Terminal `lab`**.

</div>

---

## Contexte Métier

L'équipe de l'Université Horizon utilise Docker tous les jours, mais l'a appris seule. Avant de durcir quoi que ce soit, elle veut savoir **ce qu'est vraiment un conteneur** : est-ce une petite machine virtuelle, avec sa propre frontière ? Ou un processus comme un autre ?

```text
                       Machine « lab » (un seul noyau Linux)
 ┌──────────────────────────────────────────────────────────────────────────┐
 │  docker (client) ──► /var/run/docker.sock ──► dockerd (root) ──► containerd ──► runc
 │                                                                       │
 │   ┌──────────────┐  ┌──────────────┐   des processus « ordinaires »   │
 │   │ conteneur A  │  │ conteneur B  │◄── isolés (namespaces), limités ◄┘
 │   │ sleep 3600   │  │ nginx        │    (cgroups), bridés (capabilities)
 │   └──────────────┘  └──────────────┘
 │                    NOYAU PARTAGÉ (le même pour tous)
 └──────────────────────────────────────────────────────────────────────────┘
```

| Mécanisme | Ce qu'il fait | Si on l'oublie |
| :--- | :--- | :--- |
| **namespaces** | le conteneur ne **voit** que ses processus, son réseau, ses fichiers | il voit l'hôte |
| **cgroups** | il ne **consomme** pas plus que sa part (mémoire, processus) | un conteneur affame la machine |
| **capabilities** | root dans le conteneur n'a qu'une **partie** des pouvoirs de root | `--privileged` : il a tout |

---

## Étape 0 : Préparer le dossier de travail (2 min)

**Terminal `lab`**

```bash
# Vérifie que Docker répond sans sudo
docker info --format 'Docker {{.ServerVersion}}, cgroups v{{.CgroupVersion}}'
# Copie les fichiers de l'atelier et s'y place
cp -r ~/formation/ateliers/01-Rappels-Docker/starter ~/atelier01 && cd ~/atelier01 && ls
```

Résultat attendu : `Docker 29.x.x, cgroups v2`, puis `Dockerfile  index.html`.

---

## Exercice 1 : Un conteneur est un processus (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Le processus d'un conteneur apparaît dans la liste des processus de l'hôte.
* Il ne voit pas l'hôte, mais il utilise **le même noyau** : une faille du noyau touche tous les conteneurs à la fois.

</div>

**À faire :** lancez un conteneur qui attend, puis retrouvez-le **depuis l'hôte**.

**Terminal `lab`**

```bash
# Lance en arrière-plan un conteneur nommé isole, qui attend une heure
docker run -d --name isole alpine:3.20 sleep 3600
# Numéro du processus du conteneur, vu depuis l'hôte
PID=$(docker inspect -f '{{.State.Pid}}' isole); echo "PID sur l'hôte : $PID"
# Ce processus, comme n'importe quel autre : utilisateur, numéro, commande
ps -o user,pid,cmd -p "$PID"
```

**À faire :** posez les mêmes questions dans le conteneur, puis sur l'hôte.

**Terminal `lab`**

```bash
# Dans le conteneur : nom, processus visibles, version du noyau
docker exec isole hostname
docker exec isole ps
docker exec isole uname -r
# Sur l'hôte : les mêmes questions
hostname
ps -e --no-headers | wc -l
uname -r
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
PID sur l'hôte : 4321
USER         PID CMD
root        4321 sleep 3600          ← root, sur l'hôte
8f2c1d0a9b7e                         ← nom du conteneur
PID   USER     TIME  COMMAND
    1 root      0:00 sleep 3600      ← « sleep » se croit seul (PID 1)
    7 root      0:00 ps
6.8.0-1021-aws                       ← noyau vu du conteneur…
lab
187                                  ← processus visibles sur l'hôte
6.8.0-1021-aws                       ← … le même que celui de l'hôte
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le processus du conteneur tourne sous quel utilisateur, vu de l'hôte ?
2. Pourquoi une faille du noyau Linux est-elle plus grave pour des conteneurs que pour des machines virtuelles ?

</div>

---

## Exercice 2 : Limiter la consommation et les pouvoirs (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Sans limite, un conteneur peut prendre toute la mémoire de la machine.
* Root dans un conteneur garde des pouvoirs : on les retire avec `--cap-drop ALL`. `--privileged` les donne **tous**.

</div>

**À faire :** comparez la limite mémoire d'un conteneur par défaut et d'un conteneur limité, puis faites déborder le second.

**Terminal `lab`**

```bash
# Limite mémoire par défaut : aucune (« max »)
docker run --rm alpine:3.20 cat /sys/fs/cgroup/memory.max
# Limite à 64 Mo (affichée en octets)
docker run --rm --memory 64m alpine:3.20 cat /sys/fs/cgroup/memory.max
# Un programme qui avale la mémoire, dans un conteneur limité à 64 Mo
docker run --name gourmand --memory 64m --memory-swap 64m alpine:3.20 tail /dev/zero
# Pourquoi s'est-il arrêté ?
docker inspect -f 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}' gourmand
```

Résultat attendu : `max`, puis `67108864`, puis `OOMKilled=true ExitCode=137` : le noyau a tué le conteneur, pas la machine.

**À faire :** la même action réservée à root (`chown`), avec les capabilities par défaut, sans aucune, puis avec `--privileged`.

**Terminal `lab`**

```bash
# Par défaut : root peut changer le propriétaire d'un fichier
docker run --rm alpine:3.20 sh -c 'chown nobody /tmp && echo "chown : réussi"'
# Sans aucune capability : toujours root, mais l'action est refusée
docker run --rm --cap-drop ALL alpine:3.20 sh -c 'id -u; chown nobody /tmp'
# --privileged : toutes les capabilities (masque plein) et plus aucun filtre seccomp (0)
docker run --rm --privileged alpine:3.20 grep -E '^(CapEff|Seccomp):' /proc/1/status
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
chown : réussi
0
chown: /tmp: Operation not permitted
CapEff:	000001ffffffffff
Seccomp:	0
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Vos conteneurs de production ont-ils une limite de mémoire ? Comment le vérifier ?
2. Un tutoriel conseille `--privileged` « pour que ça marche ». Que donnez-vous alors au conteneur ?

</div>

---

## Exercice 3 : L'image, ses couches, le conteneur (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Une image est un empilement de **couches en lecture seule** : chaque instruction du Dockerfile en ajoute une, et ce qui entre dans une couche y reste.
* Chaque conteneur ajoute **sa** couche d'écriture : un attaquant peut y modifier des fichiers si rien ne l'en empêche.
* Un **tag** peut changer de contenu ; un **digest** (`sha256:…`) désigne un contenu exact.

</div>

```text
 Dockerfile                          Image atelier01/annonces:1.0
 FROM nginx:1.27-alpine    ────►  couche 1 : Alpine + Nginx (base)     ┐ lecture seule,
 RUN apk add curl          ────►  couche 2 : curl                       │ partagées par
 COPY index.html …         ────►  couche 3 : la page                    ┘ tous les conteneurs
                           docker run ×2 ──► une couche d'écriture par conteneur
```

**À faire :** lisez le Dockerfile, construisez l'image, puis listez ses couches.

**Terminal `lab`**

```bash
# Le Dockerfile : 4 instructions commentées
cat Dockerfile
# Construit l'image à partir du dossier courant (.)
docker build -t atelier01/annonces:1.0 .
# Ses couches, de la plus récente à la plus ancienne
docker history atelier01/annonces:1.0
```

**À faire :** lancez deux conteneurs de cette image, « défigurez » le premier, puis comparez.

**Terminal `lab`**

```bash
# Deux conteneurs de la même image
docker run -d --name web1 atelier01/annonces:1.0
docker run -d --name web2 atelier01/annonces:1.0
# Un « attaquant » réécrit la page de web1
docker exec web1 sh -c 'echo "<h1>Site piraté</h1>" > /usr/share/nginx/html/index.html'
# Ce que servent web1, puis web2
docker exec web1 curl -s localhost
docker exec web2 curl -s localhost | grep h1
# Ce qui a changé dans la couche d'écriture de web1 (C : modifié, A : ajouté)
docker diff web1
```

**À faire :** affichez le digest de l'image de base.

**Terminal `lab`**

```bash
# L'empreinte du contenu exact de nginx:1.27-alpine
docker image inspect -f '{{index .RepoDigests 0}}' nginx:1.27-alpine
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
<h1>Site piraté</h1>
  <h1>Université Horizon - Campus Summer Portal</h1>
C /usr/share/nginx/html
C /usr/share/nginx/html/index.html
…
nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10
```

web2 n'est pas touché : chaque conteneur a sa propre couche d'écriture.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Quel réglage aurait empêché la modification de la page de web1 ? (indice : système de fichiers…)
2. Votre pipeline déploie `monimage:1.0`. Quelqu'un pousse une autre image sous le même tag. Que déploie le pipeline suivant ? Avec un digest ?

</div>

---

## Exercice 4 : Deux portes ouvertes sur l'hôte (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* `-p 8081:80` publie le port sur **toutes** les interfaces de la machine, y compris celle qui donne sur Internet.
* Être dans le groupe `docker` revient à être **root** sur l'hôte.

</div>

**À faire :** publiez un port, regardez sur quelles adresses il écoute, puis republiez-le sur la seule boucle locale.

**Terminal `lab`**

```bash
# Publie le port 80 du conteneur sur le port 8081 de lab
docker run -d --name expose -p 8081:80 atelier01/annonces:1.0
# Adresse d'écoute : 0.0.0.0 = toutes les interfaces
sudo ss -tlnp | grep 8081
# Le même conteneur, publié sur 127.0.0.1 seulement
docker rm -f expose && docker run -d --name expose -p 127.0.0.1:8081:80 atelier01/annonces:1.0
sudo ss -tlnp | grep 8081
```

Résultat attendu : `0.0.0.0:8081`, puis `127.0.0.1:8081`. Sur votre machine, seul le pare-feu AWS empêche Internet d'atteindre le premier : Docker écrit ses propres règles et passe **avant** un pare-feu comme `ufw`.

**À faire :** sans `sudo`, lisez un fichier réservé à root, grâce au groupe `docker`.

**Terminal `lab`**

```bash
# Vos groupes : docker en fait partie
id
# Sans sudo : lecture refusée
head -1 /etc/shadow
# Un conteneur monte la racine de l'hôte et lit le fichier
docker run --rm -v /:/hote alpine:3.20 head -1 /hote/etc/shadow
```

Résultat attendu : `Permission denied`, puis la première ligne du fichier.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Qui est dans le groupe `docker` sur vos serveurs ? Et votre outil de CI ?
2. Un conteneur reçoit `-v /var/run/docker.sock:/var/run/docker.sock` « pour piloter Docker ». Que peut-il faire ?

</div>

---

## À retenir

* Un conteneur est un **processus isolé** qui partage le noyau de l'hôte : ce n'est pas une machine virtuelle.
* On le **limite** (mémoire, processus) et on le **bride** (`--cap-drop ALL`) ; `--privileged` enlève tout cela.
* Une image est faite de **couches** : ce qui y entre (un secret, par exemple) y reste. Un **digest** désigne un contenu exact.
* `-p` publie sur toutes les interfaces : préférez `127.0.0.1:`. Le groupe `docker` et le socket Docker donnent **root** sur l'hôte.

L'Atelier 02 fait le même tour pour Kubernetes, sur le cluster k3s de votre machine.

---

## Critères de Validation (Checklist)

- [ ] Vous avez retrouvé le processus `sleep 3600` dans la liste des processus de l'hôte.
- [ ] Le conteneur `gourmand` affiche `OOMKilled=true`.
- [ ] `chown` est refusé avec `--cap-drop ALL`.
- [ ] `docker diff web1` montre la page modifiée ; web2 sert toujours la page d'origine.
- [ ] Vous savez expliquer pourquoi le groupe `docker` équivaut à root.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime les conteneurs et les images de l'atelier, puis le dossier de travail
docker rm -f isole gourmand web1 web2 expose
docker rmi atelier01/annonces:1.0
cd ~ && rm -rf ~/atelier01
```
