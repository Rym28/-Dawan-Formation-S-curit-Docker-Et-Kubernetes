# Atelier 09 : Analyse statique des manifests, du chart Helm et du Terraform

### Objectifs Pédagogiques :
* **Scanner** des manifests Kubernetes avec kubesec, Checkov et Trivy, et **comparer** ce que dit chaque outil.
* **Analyser** un chart Helm à partir de son rendu, et **repérer** ce que les scanners ne voient pas.
* **Lire** un fichier Terraform sans connaître l'outil, **comparer** avec sa version corrigée et **justifier** une exception.
* **Transformer** un scan en barrière : un code de retour qui arrête le pipeline.

> Programme Dawan CYB102776-F : Module 4 « Intégrer la sécurité Kubernetes dans les pipelines et la supervision » · Objectifs 2 et 3 · Durée : 60 min
>
> Reprend les Lab 01 (analyse statique des configurations) et Lab 02 (scan IaC Terraform) de la formation.

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`. kubesec, Checkov, Trivy et Helm y sont installés.
* **Terraform n'est pas installé, et c'est voulu :** rien n'est créé sur AWS. Les scanners **lisent** les fichiers.
* **Tout est donné**, versions corrigées comprises.

</div>

---

## Contexte Métier

Un collègue de l'Université Horizon a copié un manifest trouvé dans un tutoriel, et tout le durcissement était à refaire. Au même moment, un robot a trouvé le port 6443 du serveur quelques minutes après sa création : le pare-feu avait été écrit, lui aussi, à partir d'un tutoriel. Ces erreurs étaient **lisibles dans des fichiers**, avant tout déploiement.

| Outil | Ce qu'il lit | Ce qu'il répond |
| :--- | :--- | :--- |
| **kubesec** | les objets qui lancent des pods | une **note** (négative = dangereux) et des conseils |
| **Checkov** | Kubernetes, Helm, Terraform, Dockerfile… | une liste de règles **PASSED / FAILED** |
| **Trivy** (`trivy config`) | les mêmes formats | des problèmes classés par **gravité** ; il a repris les règles de **tfsec** |

---

## Étape 0 : Préparer le dossier (2 min)

**Terminal `lab`**

```bash
mkdir -p ~/atelier09 && cd ~/atelier09
cp -r ~/formation/ateliers/09-Analyse-Statique-Manifests-Helm-Terraform/starter/. .
cp -r ~/formation/campus-app/campus-chart ~/formation/ateliers/commun/campus-depart.yaml .
ls
```

Résultat attendu : `campus-chart  campus-depart.yaml  manifests  terraform  terraform-corrige`.

---

## Exercice 1 : Scanner les manifests (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Trois outils, trois façons de dire la même chose : une note, une liste de règles, une gravité.
* Un scan ne bloque rien tant qu'il ne renvoie pas un **code d'erreur**.

</div>

**À faire :** scannez le Campus de départ avec les trois outils.

**Terminal `lab`**

```bash
# kubesec : une note par Deployment
kubesec scan campus-depart.yaml | jq -r '.[] | select(.object | startswith("Deployment")) | "\(.object)\t\(.score)"'
# Checkov : le bilan, puis les règles les plus violées
checkov -f campus-depart.yaml --framework kubernetes --compact --quiet > checkov.txt
grep "Passed checks" checkov.txt; grep "^Check:" checkov.txt | sort | uniq -c | sort -rn | head -6
# Trivy : seulement les problèmes graves
trivy config -q --severity HIGH,CRITICAL campus-depart.yaml | grep -E "^(Failures|KSV)" | head -6
```

**À faire :** scannez la version durcie du backend, puis utilisez Trivy comme **barrière**.

**Terminal `lab`**

```bash
# Le bloc de sécurité du conteneur backend durci
yq 'select(.kind == "Deployment") | .spec.template.spec.containers[0].securityContext' manifests/campus-backend-durci.yaml
# Sa note kubesec
kubesec scan manifests/campus-backend-durci.yaml | jq -r '.[] | select(.object | startswith("Deployment")) | .message'
# Barrière : le code retour décide (0 = passe, 1 = refusé)
trivy config -q --severity HIGH,CRITICAL --exit-code 1 campus-depart.yaml >/dev/null; echo "départ : code $?"
trivy config -q --severity HIGH,CRITICAL --exit-code 1 manifests/campus-backend-durci.yaml >/dev/null; echo "durci  : code $?"
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
Deployment/campus-backend.campus	0
Passed checks: 219, Failed checks: 57, Skipped checks: 0
      3 Check: CKV_K8S_43: "Image should use digest"
      3 Check: CKV_K8S_23: "Minimize the admission of root containers"
Failures: 9 (HIGH: 9, CRITICAL: 0)
…
Passed with a score of 14 points
départ : code 1
durci  : code 0
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Checkov signale encore « Image should use digest » sur le fichier durci. Est-ce grave ? Que feriez-vous ?
2. Lequel des trois outils mettriez-vous en barrière dans votre pipeline, et pourquoi ?

</div>

---

## Exercice 2 : Analyser le chart Helm (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* On scanne le **rendu** du chart (`helm template`) : c'est ce qui sera vraiment déployé.
* « Aucune alerte » ne veut pas dire « aucun problème » : un mot de passe banal passe sous le radar des scanners.

</div>

**Terminal `lab`**

```bash
# Le rendu du chart, puis son scan
helm template campus ./campus-chart -n campus > rendu.yaml
grep -c "^kind:" rendu.yaml
trivy config -q --severity HIGH,CRITICAL rendu.yaml | grep "^Failures"
# Les scanners cherchent-ils les secrets ?
trivy fs -q --scanners secret ./campus-chart; echo "Trivy secrets : code $?"
# Votre recherche à vous
grep -n -i "password" ./campus-chart/values.yaml
```

Résultat attendu : `9` objets, `Failures: 9 (HIGH: 9…)`, Trivy ne trouve **aucun** secret, et `grep` trouve `password: campus_secure_password`. Les scanners repèrent les clés au format connu (AWS, GitHub…), pas un mot de passe ordinaire.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Ce mot de passe est dans Git depuis la création du chart. Que faut-il faire, dans l'ordre ?
2. Comment passer le mot de passe au déploiement sans l'écrire dans `values.yaml` ? (indice : `--set`, variable Bitbucket sécurisée)

</div>

---

## Exercice 3 : Lire et corriger le Terraform de l'hébergement (18 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un fichier Terraform se lit sans connaître Terraform : on y cherche des **ports ouverts**, des **disques non chiffrés**, des **accès publics**.
* Une exception s'écrit **à l'endroit exact**, avec sa raison et sa date de revue.

</div>

**À faire :** lisez le fichier et notez ce qui vous choque, **avant** de scanner. Quatre blocs : le pare-feu, le rôle IAM, la machine, le bucket des sauvegardes.

**Terminal `lab`**

```bash
# Le fichier, avec les numéros de ligne (Espace pour avancer, q pour quitter)
less -N terraform/main.tf
# Le scan : problèmes graves et ligne concernée
trivy config -q --severity HIGH,CRITICAL terraform/ | grep -E "^(Failures|AWS| main)"
```

**À faire :** comparez avec la version corrigée, puis scannez-la.

**Terminal `lab`**

```bash
# Ce qui a changé, ligne à ligne
diff terraform/main.tf terraform-corrige/main.tf
# Le fichier ajouté : adresse de l'équipe, clé de chiffrement, historique des sauvegardes
cat terraform-corrige/complements.tf
# La barrière sur la version corrigée
trivy config -q --severity HIGH,CRITICAL --exit-code 1 terraform-corrige/ >/dev/null; echo "code retour : $?"
```

| Correction | Le risque évité |
| :--- | :--- |
| SSH ouvert à `var.ip_admin` seulement ; 6443 et 10250 fermés | un robot trouve l'API ou le kubelet en quelques minutes |
| `encrypted = true` | un snapshot du disque partagé par erreur se lit tel quel |
| `http_tokens = "required"`, `hop_limit = 1` (IMDSv2) | une faille SSRF ou un pod volent les identifiants AWS de la machine |
| accès public bloqué, ACL `public-read` supprimée | les sauvegardes de la base sont publiques |
| `#trivy:ignore:AWS-0104` + raison + date | la sortie vers Internet est **acceptée par écrit**, pour cette règle et à cet endroit seulement |

Résultat attendu : `Failures: 10 (HIGH: 9, CRITICAL: 1)` sur le fichier d'origine, puis `code retour : 0` sur la version corrigée.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Vos serveurs k3s n'ont peut-être pas de Terraform. Posez quand même les quatre questions : quels ports répondent depuis Internet ? Disques chiffrés ? Pods qui joignent `169.254.169.254` ? Qui lit les sauvegardes ?
2. Pourquoi un `.trivyignore` global ou `--exit-code 0` sont-ils de mauvaises façons d'ignorer une règle ?

</div>

---

## Exercice 4 : Où placer la barrière (5 min)

Dans Bitbucket Pipelines, ces scans deviennent un step qui échoue au premier problème grave. Vous l'écrirez à l'Atelier 12.

```yaml
- step:
    name: Analyse statique des configurations
    script:
      - helm template campus ./campus-chart --set database.credentials.password=factice > rendu.yaml
      - trivy config --severity HIGH,CRITICAL --exit-code 1 rendu.yaml
      - trivy config --severity HIGH,CRITICAL --exit-code 1 terraform/
```

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Un manifest appliqué à la main avec `kubectl` passe-t-il par cette barrière ? Quel contrôle, vu à l'Atelier 08, l'arrêterait ?

</div>

---

## À retenir

* Manifests, charts et Terraform se **scannent comme du code**, avant le déploiement.
* On scanne le **rendu** d'un chart ; les scanners ne trouvent pas tout (mot de passe banal, ports ouverts « voulus »).
* Une barrière ne vaut que par son **code de retour** ; une exception vise **une règle, à un endroit**, avec une raison et une date.

---

## Critères de Validation (Checklist)

- [ ] Vous avez comparé les notes et résultats des trois outils sur le Campus de départ.
- [ ] La barrière Trivy renvoie `1` sur le départ et `0` sur le backend durci.
- [ ] Vous avez trouvé le mot de passe du chart, que les scanners n'ont pas vu.
- [ ] La barrière renvoie `0` sur le Terraform corrigé, avec **une** exception justifiée.

---

## Nettoyage

**Terminal `lab`**

```bash
cd ~ && rm -rf ~/atelier09
```
