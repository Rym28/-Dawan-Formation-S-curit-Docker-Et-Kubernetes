# Atelier 05 : Durcir le Dockerfile du backend et définir une politique d'analyse d'images

### Objectifs Pédagogiques :
* **Durcir** le Dockerfile du vrai backend du Campus et **mesurer** le gain.
* **Montrer** pourquoi un registre sans authentification est dangereux, puis **monter** un registre privé avec mot de passe, déclaré à k3s.
* **Poser** une barrière d'analyse qui bloque une image vulnérable, et **produire** son inventaire (SBOM).
* **Rédiger** la politique d'analyse d'images de votre équipe.

> Programme Dawan CYB102776-F : Module 2 « Sécuriser les images, registres et exécutions Docker » · **Atelier fil rouge du module** · Objectifs 2 et 3 · Durée : 65 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`. Gardez **deux terminaux** ouverts : la construction du backend dure quelques minutes.
* **Tout est donné**, sauf le livrable : `~/livrables/POLITIQUE-ANALYSE-IMAGES.md`.
* Le registre de cet atelier écoute sur `127.0.0.1` seulement : sur la boucle locale, un registre sans TLS est acceptable pour un lab. **En production, TLS est obligatoire.**

</div>

---

## Contexte Métier

Le backend Spring Boot du Campus est construit par un Dockerfile minimal : JRE complet, root, aucun contrôle. Les images partent sur Docker Hub, et un collègue propose « un petit registre interne, sans mot de passe, c'est plus simple ». La direction demande une règle écrite : **quelle image a le droit d'aller en production ?**

```text
 Dockerfile ──► hadolint ──► build ──► trivy (barrière) ──► registre privé ──► k3s
                                         │ refus si HIGH/CRITICAL            (mot de passe)
                                         └──► SBOM (inventaire)
```

---

## Étape 0 : Préparer le dossier (3 min)

**Terminal `lab`**

```bash
# Le Campus de départ, le backend et les fichiers de l'atelier
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
mkdir -p ~/atelier05 ~/livrables
cp -r ~/formation/campus-app/backend ~/atelier05/
cp ~/formation/ateliers/05-Registre-Prive-Politique-Analyse/starter/* ~/atelier05/
cp --update=none ~/atelier05/POLITIQUE-ANALYSE-IMAGES.md ~/livrables/
cd ~/atelier05 && ls
# Le Dockerfile actuel du backend
cat backend/Dockerfile
```

---

## Exercice 1 : Durcir le Dockerfile du backend (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Les mêmes règles qu'à l'Atelier 04 s'appliquent à une vraie application Java.
* Le durcissement corrige les failles du **système** de l'image ; celles des **bibliothèques** de l'application demandent une mise à jour du code.

</div>

**À faire :** installez le Dockerfile durci et lancez sa construction (3 à 5 minutes au premier passage).

**Terminal `lab`**

```bash
# Garde l'ancien Dockerfile pour comparer, installe le nouveau et son .dockerignore
mv backend/Dockerfile backend/Dockerfile.avant
cp Dockerfile.durci backend/Dockerfile && cp dockerignore.durci backend/.dockerignore
# Construit l'image durcie
docker build -t campus/backend:1.1.0 backend
```

**À faire :** pendant la construction, dans le **second** terminal, comparez les deux Dockerfiles et mesurez l'image actuelle.

**Terminal `lab`** (second terminal)

```bash
cd ~/atelier05
# Les différences
diff backend/Dockerfile.avant backend/Dockerfile
# hadolint sur chacun
hadolint backend/Dockerfile.avant; hadolint backend/Dockerfile && echo "Dockerfile durci : aucune remarque"
# L'image publiée aujourd'hui : utilisateur, taille
docker run --rm --entrypoint id regaieg/campus:backend-1.0.0
docker images regaieg/campus:backend-1.0.0
```

**À faire :** une fois la construction finie, comparez les failles graves corrigeables, **système** puis **bibliothèques**.

**Terminal `lab`**

```bash
# Utilisateur de la nouvelle image, et le JAR est-il modifiable ?
docker run --rm --entrypoint sh campus/backend:1.1.0 -c 'id; touch /app/app.jar'
# Failles HIGH et CRITICAL corrigeables, avant puis après
for image in regaieg/campus:backend-1.0.0 campus/backend:1.1.0; do
  for type in os library; do
    echo -n "$image $type : "
    trivy image -q --scanners vuln --pkg-types $type --severity HIGH,CRITICAL --ignore-unfixed --format json "$image" \
      | jq '[.Results[]?.Vulnerabilities // [] | length] | add // 0'
  done
done
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
uid=10001(campus) gid=10001(campus) groups=10001(campus)
touch: /app/app.jar: Permission denied
regaieg/campus:backend-1.0.0 os : 9
regaieg/campus:backend-1.0.0 library : 49
campus/backend:1.1.0 os : 0
campus/backend:1.1.0 library : 45
```

Les nombres changent avec la base de Trivy. Le système est propre ; les bibliothèques ne bougent pas.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Pourquoi le durcissement du Dockerfile ne change-t-il rien aux failles des bibliothèques ? Qui doit les corriger ?

</div>

---

## Exercice 2 : Un registre privé, avec mot de passe (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un registre sans authentification laisse **n'importe qui remplacer** vos images.
* k3s a besoin qu'on lui déclare le registre et ses identifiants, dans `registries.yaml`.

</div>

**À faire :** jouez l'attaque sur le registre « tout simple » proposé par le collègue.

**Terminal `lab`**

```bash
# VOLONTAIREMENT NON SÉCURISÉ — démonstration : sans mot de passe
docker run -d --name registre-ouvert -p 127.0.0.1:5000:5000 registry:2.8.3
# L'équipe y pousse son backend
docker tag campus/backend:1.1.0 127.0.0.1:5000/campus/backend:1.1.0 && docker push -q 127.0.0.1:5000/campus/backend:1.1.0
# L'attaquant publie SON image sous le même nom et le même tag
docker tag alpine:3.20 127.0.0.1:5000/campus/backend:1.1.0 && docker push -q 127.0.0.1:5000/campus/backend:1.1.0
# L'équipe retire « son » backend… et obtient Alpine
docker rmi 127.0.0.1:5000/campus/backend:1.1.0 && docker pull -q 127.0.0.1:5000/campus/backend:1.1.0
docker run --rm 127.0.0.1:5000/campus/backend:1.1.0 cat /etc/os-release | head -1
# Fin de la démonstration
docker rm -f -v registre-ouvert && docker rmi 127.0.0.1:5000/campus/backend:1.1.0
```

Résultat attendu : `NAME="Alpine Linux"`. Le registre n'a demandé l'identité de personne.

**À faire :** lancez le registre privé : un compte `campus-ci` au mot de passe aléatoire, et le conteneur durci comme à l'Atelier 04.

**Terminal `lab`**

```bash
# Un mot de passe aléatoire, lisible par vous seul, et son empreinte bcrypt pour le registre
mkdir -p ~/registre/auth && cd ~/registre
(umask 077; openssl rand -hex 16 > mdp-campus-ci.txt)
htpasswd -n -i -B campus-ci < mdp-campus-ci.txt > auth/htpasswd
# Le registre : boucle locale, mot de passe obligatoire, conteneur durci
docker run -d --name registre --restart unless-stopped -p 127.0.0.1:5000:5000 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --memory 256m \
  -v registre-data:/var/lib/registry -v ~/registre/auth:/auth:ro \
  -e REGISTRY_AUTH=htpasswd -e REGISTRY_AUTH_HTPASSWD_REALM="Registre Horizon" \
  -e REGISTRY_AUTH_HTPASSWD_PATH=/auth/htpasswd \
  registry:2.8.3
# Sans identifiants : refusé (401)
curl -s -o /dev/null -w 'sans mot de passe : %{http_code}\n' http://127.0.0.1:5000/v2/_catalog
# Connexion (le mot de passe passe par l'entrée standard), puis push
docker login 127.0.0.1:5000 -u campus-ci --password-stdin < mdp-campus-ci.txt
docker tag campus/backend:1.1.0 127.0.0.1:5000/campus/backend:1.1.0 && docker push -q 127.0.0.1:5000/campus/backend:1.1.0
```

**À faire :** déclarez le registre à k3s, puis déployez le backend depuis ce registre.

**Terminal `lab`**

```bash
# Le fichier de déclaration (le mot de passe y est inséré au moment de l'installation)
cat ~/atelier05/registries.yaml
sudo test -f /etc/rancher/k3s/registries.yaml && sudo cp /etc/rancher/k3s/registries.yaml /etc/rancher/k3s/registries.yaml.avant-atelier05
sed "s/MOT_DE_PASSE/$(cat ~/registre/mdp-campus-ci.txt)/" ~/atelier05/registries.yaml | sudo install -m 600 /dev/stdin /etc/rancher/k3s/registries.yaml
# k3s lit ce fichier au démarrage (les pods continuent de tourner)
sudo systemctl restart k3s && kubectl wait --for=condition=Ready node/lab --timeout=120s
# Le backend du Campus, depuis le registre privé
kubectl -n campus set image deployment/campus-backend backend=127.0.0.1:5000/campus/backend:1.1.0
kubectl -n campus rollout status deployment/campus-backend --timeout=240s
kubectl -n campus exec deploy/campus-backend -- id
```

Résultat attendu : `sans mot de passe : 401`, `Login Succeeded`, puis `uid=10001(campus)` dans le pod.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le mot de passe de `campus-ci` est écrit dans `/etc/rancher/k3s/registries.yaml`. Qui peut le lire ? Et dans votre pipeline Bitbucket, où serait-il rangé ?
2. Votre équipe a-t-elle un compte de registre **en lecture seule** pour les nœuds, distinct de celui qui pousse ?

</div>

---

## Exercice 3 : Une barrière d'analyse et un inventaire (10 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Une barrière n'arrête rien si elle ne renvoie pas un **code d'erreur** (`--exit-code 1`).
* Une exception est **écrite, justifiée et datée** ; on ne baisse jamais le seuil.

</div>

**Terminal `lab`**

```bash
cd ~/atelier05
# La barrière : HIGH ou CRITICAL corrigeable = refus
trivy image -q --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 campus/backend:1.1.0 | grep "^Total"
echo "code retour : ${PIPESTATUS[0]}"
# Le modèle d'exception
cat trivyignore.exemple
# L'inventaire de l'image, au format CycloneDX
trivy image -q --format cyclonedx --output ~/livrables/sbom-backend-1.1.0.cdx.json campus/backend:1.1.0
# « Utilisons-nous le pilote PostgreSQL, en quelle version ? » : la réponse est dans l'inventaire
jq -r '.components[] | select(.name=="postgresql" or .name=="spring-webmvc") | "\(.name) \(.version)"' ~/livrables/sbom-backend-1.1.0.cdx.json
```

Résultat attendu : un total non nul, `code retour : 1`. **L'image est refusée, et c'est voulu** : ses bibliothèques datent de Spring Boot 3.2.4. La correction (montée de version) se fait à l'Atelier 12, dans le pipeline.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Une CVE critique est publiée demain sur `postgresql`. Comment l'inventaire vous dit-il, en une commande, quelles images sont touchées ?

</div>

---

## Exercice 4 : Rédiger la politique d'analyse d'images (15 min)

**À faire :** complétez `~/livrables/POLITIQUE-ANALYSE-IMAGES.md` (`micro ~/livrables/POLITIQUE-ANALYSE-IMAGES.md`), pour **votre** équipe. Appuyez-vous sur ce que vous venez de faire :

| Partie | Ce que vous avez sous les yeux |
| :--- | :--- |
| 1. Images de base | `eclipse-temurin:21-jre-alpine`, `nginx-unprivileged`, `postgres:16-alpine` |
| 2. Dockerfile | les lignes du tableau de l'Atelier 04, `hadolint` |
| 3. Quand analyser | `hadolint` avant, `trivy image --exit-code 1` avant le push, un scan chaque nuit |
| 4. Seuils | `--severity HIGH,CRITICAL --ignore-unfixed` |
| 5. Exceptions | le modèle `trivyignore.exemple` |
| 6. Registre | compte `campus-ci`, port sur la boucle locale |
| 7. Traçabilité | le SBOM CycloneDX |

---

## À retenir

* Un Dockerfile durci règle les failles du **système** ; les **bibliothèques** se corrigent en montant les versions de l'application.
* Un registre doit **authentifier** qui pousse et qui tire ; k3s le connaît par `registries.yaml`.
* Une barrière renvoie un **code d'erreur** ; une exception a une **date de fin** ; un SBOM répond à « sommes-nous touchés ? ».

---

## Critères de Validation (Checklist)

- [ ] `campus/backend:1.1.0` tourne en `uid=10001`, avec 0 faille système grave corrigeable.
- [ ] Le registre répond `401` sans mot de passe, et le backend du Campus vient de `127.0.0.1:5000`.
- [ ] La barrière Trivy renvoie `1` sur l'image, et vous savez expliquer pourquoi.
- [ ] `~/livrables/sbom-backend-1.1.0.cdx.json` existe.
- [ ] **Livrable :** `~/livrables/POLITIQUE-ANALYSE-IMAGES.md` n'a plus de `???`.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime le registre, sa déclaration à k3s, les images, le Campus et les dossiers de travail ; garde ~/livrables
bash ~/formation/ateliers/05-Registre-Prive-Politique-Analyse/scripts/nettoyer-atelier05.sh
docker volume rm registre-data
```
