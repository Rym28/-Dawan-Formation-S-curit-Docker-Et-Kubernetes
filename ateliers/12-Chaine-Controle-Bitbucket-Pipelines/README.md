# Atelier 12 : Définir une chaîne de contrôle de sécurité, de la build à la production (Bitbucket Pipelines)

### Objectifs Pédagogiques :
* **Relier** Bitbucket à votre machine par un runner auto-hébergé, sans exposer l'API du cluster, et **mesurer** ses risques.
* **Lire** et **lancer** une chaîne dont chaque contrôle bloque : secrets, Dockerfiles, configurations, image.
* **Corriger** ce que la chaîne refuse, et **encadrer** ce qui reste par des exceptions justifiées et datées.
* **Livrer** en production par **digest**, après approbation humaine, avec un compte Kubernetes limité.

> Programme Dawan CYB102776-F : Module 4 « Intégrer la sécurité Kubernetes dans les pipelines et la supervision » · **Atelier fil rouge du module** · Objectifs 2 et 3 · Durée : 105 min
>
> Reprend le Lab 06 (chaîne de contrôle de la build à la production) de la formation, avec l'outil des stagiaires : **Bitbucket Pipelines**. La version GitHub Actions est en annexe.

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab` depuis votre PC (deux fenêtres seront utiles).
* **À créer avant l'atelier :** un compte **Bitbucket Cloud** gratuit et un espace de travail (*workspace*) personnel, pas celui de votre entreprise.
* **Tout est donné :** le pipeline (`starter/bitbucket-pipelines.yml`) et les corrections (`starter/correctifs/`). Votre travail : lire, lancer, comprendre chaque refus, et remplir le livrable.
* **Livrables :** `bitbucket-pipelines.yml` dans votre dépôt, et `~/livrables/CHAINE-CONTROLE.md`.

</div>

---

## Contexte Métier

L'équipe de l'Université Horizon livre le Campus avec **Bitbucket Pipelines**. Son pipeline tient en trois lignes : construire, pousser, déployer. Tout ce qui est poussé part en production, y compris un mot de passe oublié ou une bibliothèque vulnérable. Les attaquants l'ont compris : avec l'aide de l'IA, ils fouillent les dépôts à la recherche de secrets et visent les pipelines, qui détiennent les clés de la production.

```text
   dev ──push──►  ┌─ 1. secrets (gitleaks) ─────────┐
                  ├─ 2. Dockerfiles (hadolint) ─────┤   un seul échec : rien n'est publié
   main ─merge─►  ├─ 3. configurations (trivy) ─────┤
                  └─ 4. image : build, scan, SBOM ──┘
                                  │  main seulement
                                  ▼
                  5. publier ──► registre 127.0.0.1:5000 ──► 6. déployer en production
                                 (digest sha256:…)           (clic humain, compte limité)
```

---

## Étape 0 : Préparer la machine `lab` (5 min)

**À faire :** lancez le script de préparation. Il dure environ cinq minutes : lisez l'encadré « Comprendre » de l'exercice 1 pendant ce temps.

**Terminal `lab`**

```bash
# Retire le registre de l'atelier 05 (même port) et l'ancien namespace campus ; sans effet si vous n'avez pas fait l'atelier 05
bash ~/formation/ateliers/05-Registre-Prive-Politique-Analyse/scripts/nettoyer-atelier05.sh
# Installe gitleaks et Java, démarre le registre local, déploie le Campus, crée le compte limité du pipeline
bash ~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/scripts/preparer-atelier.sh
```

| Ce que le script met en place | Pourquoi |
| :--- | :--- |
| utilisateur `bbrunner` | le runner ne tourne pas sous votre compte : il ne voit pas votre kubeconfig d'administrateur |
| registre `registry:2.8.3` sur `127.0.0.1:5000` | joignable depuis `lab` seulement ; déclaré en HTTP dans `/etc/rancher/k3s/registries.yaml` |
| ServiceAccount `bitbucket-deployer` et son Role | l'identité du pipeline dans le cluster (`manifests/rbac-bitbucket-deployer.yaml`) |
| `/home/bbrunner/.kube/campus-deployer.yaml` | le kubeconfig de ce compte, valable **8 heures**, hors du dépôt |

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

Les lignes `[OK]` s'enchaînent de `1/8` à `8/8`, puis :

```text
==> Vérifications finales
    [OK] bbrunner peut utiliser Docker
    [OK] le déployeur peut patcher campus-backend
    [OK] le déployeur ne peut PAS lire les Secrets
    [OK] le Campus répond sur le NodePort 30080

Préparation terminée. Reprenez l'énoncé à l'exercice 1.
```

</details>

<details class="warning" markdown>
<summary><strong>🔄 Repartez de zéro, ou le script s'arrête sur Gatekeeper</strong></summary>

Gatekeeper (atelier 08) refuserait l'image du registre local. Désinstallez-le, puis relancez le script ; il est réexécutable sans risque.

**Terminal `lab`**

```bash
# Désinstalle Gatekeeper : règles, release Helm, CRD, namespace
kubectl delete constrainttemplates --all
helm uninstall gatekeeper -n gatekeeper-system
kubectl delete crd -l gatekeeper.sh/system=yes
kubectl delete namespace gatekeeper-system --ignore-not-found
# Supprime le namespace campus, avec ses labels et ses NetworkPolicies
kubectl delete namespace campus --ignore-not-found
# Relance la préparation
bash ~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/scripts/preparer-atelier.sh
```

Le jeton du déployeur a expiré (après une nuit, par exemple) ? Relancer le script en crée un nouveau.

</details>

---

## Exercice 1 : Relier Bitbucket à `lab` (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un runner auto-hébergé **appelle** Bitbucket : aucun port n'est ouvert vers votre cluster.
* Ce runner exécute le code de toute branche poussée : c'est une machine sensible.

</div>

<div class="admonition info" markdown>
<p class="admonition-title"><strong>Comprendre : pourquoi un runner auto-hébergé ?</strong></p>

```text
 Runner Atlassian (cloud)                     Runner auto-hébergé (lab)
 ────────────────────────                     ─────────────────────────
 Bitbucket ──► VM Atlassian                   Bitbucket ◄── HTTPS sortant ── runner (lab)
                  │ doit joindre l'API                                          │
                  ▼                                                             ▼
        API k3s:6443 ouverte sur Internet ✗                    API k3s sur 127.0.0.1:6443 ✓
```

| | Runner Atlassian | Runner auto-hébergé « Linux Shell » |
| :--- | :--- | :--- |
| **Accès à k3s et au registre** | il faut les exposer | direct, en local |
| **Minutes de build** du plan gratuit (50 par mois) | consommées | non consommées |
| **Isolation** | conteneur neuf à chaque step | les commandes s'exécutent **sur l'hôte**, sous le compte du runner |
| **Entretien** | Atlassian | vous : mises à jour, nettoyage, surveillance |

« Linux Shell » veut dire : pas d'`image:`, pas de `services: docker`, pas de *pipes*. Le step utilise les outils et le Docker **déjà installés** sur la machine.

</div>

### Étape 1 : Créer le dépôt et y pousser le Campus

**À faire :** dans **Bitbucket**, créez le dépôt.

1. **Create** → **Repository**. Workspace : le vôtre ; Project : créez `campus` si on vous en demande un.
2. Repository name : `campus-portal`. Laissez **Private repository** coché.
3. Include a README : **No** ; Include .gitignore : **No** ; Default branch name : `main`. Validez.

**À faire :** créez une clé SSH sur `lab`, puis affichez sa partie **publique**.

**Terminal `lab`**

```bash
# Crée une paire de clés réservée à Bitbucket (sans phrase secrète : machine de lab, détruite après la formation)
ssh-keygen -t ed25519 -N "" -C "lab-formation" -f ~/.ssh/bitbucket
# Indique à SSH d'utiliser cette clé pour bitbucket.org
printf 'Host bitbucket.org\n  IdentityFile ~/.ssh/bitbucket\n  IdentitiesOnly yes\n' >> ~/.ssh/config && chmod 600 ~/.ssh/config
# Affiche la clé publique, à copier
cat ~/.ssh/bitbucket.pub
```

**À faire :** dans **Bitbucket**, roue dentée → **Personal Bitbucket settings** → **SSH keys** → **Add key** : collez la clé.

**À faire :** préparez le dépôt local et poussez l'application sur `main`.

**Terminal `lab`**

```bash
# Copie les trois parties utiles du Campus dans un nouveau dossier
mkdir -p ~/campus-portal && cd ~/campus-portal
cp -r ~/formation/campus-app/backend ~/formation/campus-app/frontend ~/formation/campus-app/campus-chart .
# Ce qui ne doit jamais entrer dans le dépôt
printf 'target/\n.env\n*.pem\n*.key\n*kubeconfig*\n' > .gitignore
# Crée le dépôt et son premier commit (adaptez le nom et l'adresse)
git init -b main
git config user.name "<prenom>" && git config user.email "<prenom>@example.com"
git add . && git commit -qm "Campus Summer Portal : version de départ"
# Relie le dépôt à Bitbucket et pousse (répondez yes à la première connexion)
git remote add origin git@bitbucket.org:<espace>/campus-portal.git
git push -u origin main
```

Dans **Bitbucket**, l'onglet **Source** montre les dossiers `backend`, `frontend` et `campus-chart`.

### Étape 2 : Démarrer le runner

**À faire :** dans **Bitbucket**, depuis le dépôt `campus-portal` :

1. **Repository settings** → **Pipelines** → **Settings** : activez **Enable Pipelines**.
2. **Repository settings** → **Pipelines** → **Runners** → **Add runner**. Choisissez un runner **du dépôt** (*repository runner*), pas du workspace : il n'exécutera que ce dépôt.
3. System and architecture : **Linux Shell (x86_64)** ; Runner name : `lab`. Cliquez sur **Next** : Bitbucket affiche les commandes à lancer. **Gardez cette fenêtre ouverte** : le secret OAuth n'est montré qu'une fois.

**À faire :** ouvrez un terminal persistant (il survit à la fermeture de SSH), puis devenez `bbrunner`.

**Terminal `lab`**

```bash
# Ouvre une session tmux nommée « runner »
tmux new -s runner
```

```bash
# Dans tmux : prend l'identité de l'utilisateur dédié
sudo -iu bbrunner
```

**À faire :** collez les commandes affichées par Bitbucket, **une par une** : téléchargement, extraction, puis démarrage. La dernière ressemble à celle-ci ; mettez une **espace devant**, pour que le secret n'entre pas dans l'historique du shell.

**Terminal `lab`, utilisateur `bbrunner`** (exemple, ne pas copier)

```text
 ./start.sh --accountUuid {…} --repositoryUuid {…} --runnerUuid {…}
            --OAuthClientId … --OAuthClientSecret … --runtime linux-shell --workingDirectory ../temp
```

Quand le journal annonce l'état `ONLINE`, détachez la session : `Ctrl+B`, puis `D`. Le runner continue de tourner ; `tmux attach -t runner` y revient.

Résultat attendu : dans **Bitbucket**, page **Runners**, le runner `lab` est **ONLINE**. Notez ses **deux étiquettes** : elles vont dans votre pipeline.

<details class="tip" markdown>
<summary><strong>Indice : le runner reste OFFLINE ou s'arrête</strong></summary>

* `UnsupportedClassVersionError` : la version de Java est trop ancienne pour ce runner. `java -version` doit afficher 25.
* `Permission denied` : vérifiez que vous êtes bien `bbrunner` (`whoami`) et que l'archive a été extraite dans `/home/bbrunner`.
* Fenêtre Bitbucket fermée trop tôt : supprimez ce runner dans la page **Runners** et recommencez l'ajout.

</details>

### Étape 3 : Vérifier les droits du pipeline

**À faire :** interrogez l'API avec l'identité du déployeur, avant de lui confier la production.

**Terminal `lab`**

```bash
# Raccourci : kubectl exécuté par bbrunner, avec le kubeconfig limité
kdep() { sudo -iu bbrunner kubectl --kubeconfig /home/bbrunner/.kube/campus-deployer.yaml "$@"; }
# Modifier campus-backend ?
kdep auth can-i patch deployment/campus-backend -n campus
# Modifier campus-postgres ? lire les Secrets ? ouvrir un shell dans un pod ? agir dans kube-system ?
kdep auth can-i patch deployment/campus-postgres -n campus
kdep auth can-i get secrets -n campus
kdep auth can-i create pods/exec -n campus
kdep auth can-i list pods -n kube-system
```

Résultat attendu : `yes`, puis quatre fois `no`.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Un collègue pousse sur une branche `test` un `bitbucket-pipelines.yml` contenant `- cat ~/.kube/campus-deployer.yaml`. Que se passe-t-il ? Qui doit donc avoir le droit d'écrire dans ce dépôt ?
2. Le jeton du déployeur est volé. Que peut faire l'attaquant avec ce **seul** jeton, et pendant combien de temps ?

</div>

---

## Exercice 2 : Lire la chaîne et la lancer (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un contrôle ne bloque que s'il **renvoie un code d'erreur** : sinon, c'est un simple affichage.
* Toutes les branches sont contrôlées ; seule `main` publie et déploie.

</div>

**À faire :** créez la branche `dev`, copiez le pipeline, adaptez ses deux étiquettes si celles de votre runner diffèrent, puis lisez-le.

**Terminal `lab`**

```bash
cd ~/campus-portal
git switch -c dev
cp ~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/starter/bitbucket-pipelines.yml .
# Les étiquettes du runner (page Runners de Bitbucket) : self.hosted et linux.shell par défaut
grep -n -A2 "runs-on: &runner" bitbucket-pipelines.yml
cat bitbucket-pipelines.yml
```

| Dans le pipeline | Ce que ça fait |
| :--- | :--- |
| `clone: depth: full` | tout l'historique : gitleaks cherche aussi les secrets des anciens commits |
| `--exit-code 1` (gitleaks, trivy) | le step **échoue** au premier problème : c'est ce qui en fait une barrière |
| `--severity HIGH,CRITICAL --ignore-unfixed` | le seuil écrit : seules les failles graves **et corrigeables** bloquent |
| `--format cyclonedx` + `artifacts` | l'inventaire de l'image, conservé avec le pipeline |
| `docker inspect … RepoDigests` | l'empreinte exacte de l'image publiée, transmise au déploiement |
| `deployment: production`, `trigger: manual` | le déploiement attend un **clic humain** |
| `KUBECONFIG=…campus-deployer.yaml` | un compte qui ne peut modifier **que** `campus-backend` |
| `rollout status … \|\| rollout undo` | en cas d'échec, retour automatique à la version précédente |

**À faire :** poussez sur `dev`, **sans rien corriger** du Campus.

**Terminal `lab`**

```bash
git add bitbucket-pipelines.yml && git commit -m "ci: chaine de controle"
git push -u origin dev
```

**À faire :** ouvrez **Pipelines** dans **Bitbucket**, puis le pipeline **#1** (3 à 6 minutes). Pendant ce temps, commencez le livrable.

**Terminal `lab`**

```bash
mkdir -p ~/livrables && cp --update=none ~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/starter/CHAINE-CONTROLE.md ~/livrables/
micro ~/livrables/CHAINE-CONTROLE.md
```

<details class="example" markdown>
<summary><strong>Résultat attendu : le pipeline #1 échoue, à deux endroits</strong></summary>

| Step | Verdict | Ce que dit le journal |
| :--- | :---: | :--- |
| 1. Secrets | vert | `no leaks found` |
| 2. Dockerfiles | vert | rien |
| 3. Configurations | **rouge** | `DS-0002 (HIGH)` sur les deux Dockerfiles (pas de `USER`) ; `KSV-0014` et `KSV-0118` sur le chart |
| 4. Image | **rouge** | une cinquantaine de failles, presque toutes dans les bibliothèques Java |

Aucun step 5 ni 6 : `dev` ne publie pas.

</details>

<details class="tip" markdown>
<summary><strong>Indice : le pipeline échoue pour une autre raison</strong></summary>

* **Aucun runner** : `tmux attach -t runner` ; les étiquettes de `runs-on` sont-elles celles de la page **Runners** ?
* **Erreur de configuration** avant tout step : Bitbucket indique la ligne, le plus souvent un problème d'indentation.
* **`permission denied` sur le socket Docker** : le runner a été démarré avant l'ajout au groupe `docker`. Arrêtez-le (`Ctrl+C` dans tmux), quittez `bbrunner` (`exit`), revenez-y et relancez.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. hadolint (step 2) est vert, alors que le Dockerfile du backend tourne en root. Qui l'a vu ? Qu'en déduisez-vous sur le choix des outils ?
2. D'où viennent la plupart des failles de l'image : du système, ou de l'application ?

</div>

---

## Exercice 3 : Corriger, encadrer, revérifier (25 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Le premier passage d'une chaîne sur un dépôt existant est presque toujours **rouge** : c'est sa valeur.
* On **corrige** ce qui peut l'être, on **date** ce qui ne peut pas l'être aujourd'hui, on ne **désactive** jamais le contrôle.

</div>

**À faire :** appliquez les trois corrections fournies.

**Terminal `lab`**

```bash
C=~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/starter
# 1. Dockerfiles : un utilisateur non-root, et les correctifs Ubuntu dans l'image du backend
diff backend/Dockerfile $C/correctifs/backend.Dockerfile; cp $C/correctifs/backend.Dockerfile backend/Dockerfile
diff frontend/Dockerfile $C/correctifs/frontend.Dockerfile; cp $C/correctifs/frontend.Dockerfile frontend/Dockerfile
# 2. Bibliothèques : passage à Spring Boot 4.2.0, préparé et testé par l'équipe de développement
git apply --stat $C/spring-boot-4.2.patch && git apply $C/spring-boot-4.2.patch
git --no-pager diff --stat backend/
# 3. Le chart n'est pas déployé par ce pipeline : deux exceptions écrites, justifiées, expirant dans 30 jours
sed "s/ECHEANCE/$(date -d '+30 days' +%F)/" $C/correctifs/trivyignore > .trivyignore && cat .trivyignore
```

| Correction | Pourquoi |
| :--- | :--- |
| `USER 10001:10001`, `USER 101` | plus de conteneur root (`DS-0002`) |
| `apt-get upgrade` dans l'image d'exécution | les correctifs Ubuntu publiés depuis l'image de base |
| Spring Boot `3.2.4` → `4.2.0` | une version maintenue : Tomcat, Spring et le pilote PostgreSQL corrigés. Le prix d'un retard de mises à jour : un changement de génération |
| `.trivyignore` avec `exp:` | Trivy re-signale le problème à l'échéance : l'exception ne s'oublie pas |

**À faire :** rejouez sur `lab` les contrôles rapides (les mêmes commandes que le pipeline), puis poussez.

**Terminal `lab`**

```bash
hadolint --failure-threshold warning backend/Dockerfile frontend/Dockerfile; echo "hadolint : $?"
trivy config -q --severity HIGH,CRITICAL --exit-code 1 . ; echo "trivy config : $?"
git add -A && git commit -m "fix: conteneurs non root, Spring Boot 4.2.0, exceptions datees du chart"
git push
```

**À faire :** suivez le pipeline **#2**. Pendant ce temps, remplissez les parties 2, 3 et 4 du livrable.

<details class="example" markdown>
<summary><strong>Résultat attendu : le pipeline #2 est vert</strong></summary>

Les quatre steps sont verts. Le scan du step 4 n'affiche plus que le tableau `Report Summary`, avec `0` partout, et l'onglet **Artifacts** propose `sbom-backend.cdx.json`.

</details>

<details class="warning" markdown>
<summary><strong>Le step 4 reste rouge : une faille est parue depuis la préparation de l'atelier</strong></summary>

C'est la vie normale d'une chaîne de contrôle. Prévenez le formateur, puis : **corriger** si une version corrigée existe (colonne `Fixed Version`) ; **sinon**, ajouter la CVE à `.trivyignore` avec sa justification et une échéance de **7 jours**. Ne baissez pas le seuil et ne retirez pas `--exit-code`.

</details>

---

## Exercice 4 : Protéger `main`, puis livrer en production (20 min)

### Étape 1 : Interdire le push direct sur `main`

**À faire :** dans **Bitbucket**, **Repository settings** → **Branch restrictions** → **Add a branch restriction**, pour la branche `main` :

1. **Write access** : personne. **Merge via pull request** : vous.
2. Décochez **Allow rewriting branch history** et **Allow deleting this branch**.
3. Onglet **Merge settings** (ou *Merge checks*) : au moins **1 successful build**.

**À faire :** vérifiez que la protection tient.

**Terminal `lab`**

```bash
# Tente un push direct sur main, avec un commit vide
git switch main && git commit --allow-empty -m "push direct" && git push origin main
# Annule ce commit local et revient sur dev
git reset --hard origin/main && git switch dev
```

Résultat attendu : `! [remote rejected] main -> main`. Si le push passe, la règle n'est pas enregistrée.

| Protection | Plan gratuit | Plan Premium |
| :--- | :---: | :---: |
| Interdire le push direct, la réécriture et la suppression de `main` | oui | oui |
| *Merge checks* (pipeline vert, approbations) | **avertissement seulement** : la fusion reste possible | fusion bloquée |
| Choisir qui peut déployer en production | non : toute personne ayant le droit d'écriture | oui |

Les offres d'Atlassian changent : vérifiez la ligne qui vous concerne avant de compter dessus. En plan gratuit, la barrière réelle est **la chaîne elle-même** : `main` rejoue tous les contrôles avant de publier.

### Étape 2 : Fusionner et déployer

**À faire :** dans **Bitbucket** :

1. **Pull requests** → **Create** : de `dev` vers `main`. Relisez l'onglet des différences, puis **Merge**.
2. Le pipeline **#3** démarre sur `main` : quatre contrôles, puis **5. Publier**. Il s'arrête alors et attend.
3. Avant de cliquer, demandez-vous : qu'est-ce que je vérifie pour approuver ? Puis lancez le step 6 avec **Deploy**.

**À faire :** une fois le step 6 vert, contrôlez ce qui tourne vraiment.

**Terminal `lab`**

```bash
# L'image demandée par le Deployment : une empreinte, pas un tag
kubectl -n campus get deployment campus-backend -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
# De l'empreinte au commit : le tag du registre local porte les 7 premiers caractères du commit
docker images --digests 127.0.0.1:5000/campus/backend
# L'utilisateur du conteneur : ce n'est plus root
kubectl -n campus exec deploy/campus-backend -- id -u
# Le Campus répond, à travers le frontend
curl -s http://127.0.0.1:30080/api/dashboard; echo
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
127.0.0.1:5000/campus/backend@sha256:075069f5…
REPOSITORY                      TAG       DIGEST               …
127.0.0.1:5000/campus/backend   3f9c1ab   sha256:075069f5…     …
10001
{"departments":3,"publishedOffers":3,"applications":2,"pendingApplications":1,"acceptedApplications":1}
```

</details>

<details class="tip" markdown>
<summary><strong>Indice : le step 6 échoue</strong></summary>

* `Unauthorized` : le jeton a expiré (8 heures). Relancez le script de l'étape 0, puis le step.
* `forbidden` : lisez la ressource refusée ; votre commande touche autre chose que `campus-backend`.
* `exceeded its progress deadline` ou délai dépassé : `kubectl -n campus get events --sort-by=.lastTimestamp | tail`. Le retour arrière a déjà remis l'ancienne version.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Vous lancez `kubectl edit` avec votre kubeconfig d'administrateur et remettez `regaieg/campus:backend-1.0.0`. Lequel des contrôles de la chaîne vous arrête ? Qu'est-ce qui pourrait le faire (Atelier 08) ?
2. Une faille critique paraît demain dans Tomcat. Personne ne pousse de code : qui prévient l'équipe ? (indice : **Pipelines** → **Schedules**)

</div>

---

## Exercice 5 : Terminer le livrable (10 min)

**À faire :** terminez `~/livrables/CHAINE-CONTROLE.md` : parties **5** (runner) et **6** (ce qui manque), puis la **grille de 14 critères** en partie 7. Comptez un point seulement si vous pouvez montrer la preuve.

**Terminal `lab`**

```bash
cp ~/campus-portal/bitbucket-pipelines.yml ~/livrables/
cp ~/campus-portal/.trivyignore ~/livrables/trivyignore.txt
grep -c '???' ~/livrables/CHAINE-CONTROLE.md
```

---

## À retenir

* Une chaîne de contrôle **bloque** : code de retour, seuil écrit, aucune étape « pour information ».
* On corrige, ou on accepte **par écrit et pour une durée limitée** : jamais en désactivant le contrôle.
* Ce qui est testé est ce qui est déployé : même image, désignée par son **digest**.
* Le pipeline détient les clés de la production : compte limité à **un** Deployment, jeton court, runner isolé.

La chaîne contrôle ce qui passe **par elle**. Elle ne voit ni un `kubectl` lancé à la main (admission, Atelier 08), ni un conteneur attaqué (détection, Atelier 11), ni une image propre qui vieillit (Atelier 13).

---

## Critères de Validation (Checklist)

- [ ] Le runner `lab` est **ONLINE** et tourne sous `bbrunner`.
- [ ] Le pipeline **#1** (`dev`) est rouge aux steps 3 et 4 ; le **#2** est vert.
- [ ] `.trivyignore` contient deux exceptions commentées et datées.
- [ ] Un push direct sur `main` est refusé.
- [ ] Le step 6 a attendu un clic, et `campus-backend` utilise une image `127.0.0.1:5000/campus/backend@sha256:…`.
- [ ] **Livrable :** `~/livrables/CHAINE-CONTROLE.md` n'a plus de `???`, et la grille est notée sur 14.

---

## Nettoyage

**À faire :** dans **Bitbucket**, supprimez le runner (**Runners** → menu du runner → **Delete**). Le dépôt peut rester : il est privé et sans secret. Puis :

**Terminal `lab`**

```bash
# Arrête le runner
tmux kill-session -t runner
# Supprime le compte du pipeline : son jeton est aussitôt invalide
kubectl delete -f ~/formation/ateliers/12-Chaine-Controle-Bitbucket-Pipelines/manifests/rbac-bitbucket-deployer.yaml
# Supprime l'utilisateur du runner, son dossier et son kubeconfig
sudo pkill -u bbrunner; sleep 2; sudo userdel -r bbrunner
# Revient au Campus de départ, puis supprime le registre local et ses données
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
docker rm -f campus-registry && docker volume rm campus-registry-data
# Retire la clé SSH de lab (supprimez aussi la clé publique dans Bitbucket)
rm -f ~/.ssh/bitbucket ~/.ssh/bitbucket.pub
```

La déclaration `127.0.0.1:5000` dans `/etc/rancher/k3s/registries.yaml` peut rester : sans registre, elle est sans effet.

---

## Annexe : la même chaîne avec GitHub Actions

À lire **après** l'atelier : `starter/annexe-github-actions.yml` contient la chaîne traduite, avec un tableau de correspondance en tête. Les outils, les seuils et le compte Kubernetes ne changent pas : seul le vocabulaire change (`step` → `job`, ordre du fichier → `needs`, `trigger: manual` → *required reviewers*).
