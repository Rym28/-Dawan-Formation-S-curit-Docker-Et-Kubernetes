# Atelier 08 : Proposer un modèle de RBAC et de NetworkPolicies pour un cluster d'entreprise, et l'imposer avec Gatekeeper

### Objectifs Pédagogiques :
* **Concevoir** un modèle de droits (qui fait quoi, où) et de flux réseau (qui parle à qui) pour un cluster partagé.
* **Appliquer** ce modèle, puis le **prouver** par un script de 14 contrôles.
* **Imposer** vos propres règles à l'entrée du cluster avec le contrôleur d'admission Gatekeeper, et **déployer** une règle sans casser la production.

> Programme Dawan CYB102776-F : Module 3 « Renforcer la sécurité d'un cluster Kubernetes » · **Atelier fil rouge du module** · Objectif 2 · Durée : 70 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Livrable :** `~/livrables/MODELE-RBAC-NETPOL.md`.
* **Tout est donné :** les fichiers du modèle (`manifests/`) et les règles Gatekeeper (`manifests/gatekeeper/`). Votre travail : les lire, remplir le livrable, le justifier et l'adapter à votre cluster.

</div>

---

## Contexte Métier

L'Université Horizon passe à un **cluster partagé** : une recette, une production, une supervision. Cinq profils y travaillent. La direction demande un modèle écrit, appliqué et vérifiable : qui a le droit de faire quoi, et quels flux réseau sont permis. Et elle veut une garantie de plus : qu'aucune image `latest` n'entre plus jamais en production, même par erreur.

| Persona | Compte de test | Doit pouvoir | Ne doit **pas** pouvoir |
| :--- | :--- | :--- | :--- |
| **Développeur** | `personas/developpeur` | en recette : tout ; en production : lire objets et journaux | en production : lire les Secrets, modifier, `exec` |
| **Astreinte** | `personas/astreinte` | en production : tout lire sauf les Secrets, **redémarrer** un Deployment | `exec`, lire les Secrets |
| **Runner Bitbucket** | `runner-bitbucket`, un par environnement | mettre à jour les Deployments de **son** namespace | toucher à l'autre environnement, Secrets, `exec`, droits |
| **Auditeur** | `personas/auditeur` | lire **tout** le cluster | lire les Secrets, modifier |
| **Prometheus** | `monitoring/prometheus` | découvrir pods, services et endpoints | lire les Secrets |

```text
 kubectl apply ──► authentification ──► autorisation (RBAC) ──► ADMISSION (PSA, Gatekeeper) ──► base de k3s
                   « qui ? »             « a-t-il le droit ? »    « l'objet est-il acceptable ? »
```

---

## Étape 0 : Préparer le cluster partagé (5 min)

**Terminal `lab`**

```bash
cd ~/formation/ateliers/08-Modele-RBAC-NetPol-Gatekeeper
# Crée campus-recette, campus-prod, monitoring et les comptes des personas, SANS AUCUN DROIT
bash scripts/preparer-cluster.sh
# Copie le modèle de livrable
mkdir -p ~/livrables && cp --update=none starter/MODELE-RBAC-NETPOL.md ~/livrables/
# Point de départ : le script de vérification échoue presque partout
bash scripts/verifier-modele.sh | tail -3
```

---

## Exercice 1 : Concevoir avant d'appliquer (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* On conçoit le modèle **sur papier** : une matrice des droits, une matrice des flux. Les fichiers YAML ne font que la traduire.
* On réutilise les rôles prédéfinis de Kubernetes (`view`, `edit`) avant d'en écrire.

</div>

**À faire :** lisez les fichiers du modèle, puis remplissez les parties 2, 3 et 4 du livrable (`micro ~/livrables/MODELE-RBAC-NETPOL.md`).

**Terminal `lab`**

```bash
# Les droits : un bloc par persona, commenté
cat manifests/rbac.yaml
# Les flux d'un environnement (appliqué deux fois : recette et production)
cat manifests/netpol-campus.yaml
# Le profil Pod Security par namespace
cat manifests/namespaces.yaml
# Ce que contiennent les rôles prédéfinis view et edit (extrait)
kubectl describe clusterrole view | head -20
```

| Pour remplir… | Cherchez dans les fichiers… |
| :--- | :--- |
| la matrice RBAC | `roleRef` (quel rôle), `subjects` (qui), `namespace` (où) |
| la matrice des flux | chaque `from`, `to` et `port` |
| les profils PSA | les labels `pod-security.kubernetes.io/…` |

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le rôle prédéfini `view` ne donne pas accès aux Secrets, mais `edit` si. Qui a `edit`, et où ? Est-ce acceptable ?
2. Pourquoi l'astreinte a-t-elle un rôle écrit sur mesure (`redemarrage`) plutôt que `edit` ?

</div>

---

## Exercice 2 : Appliquer le modèle et le prouver (20 min)

**À faire :** appliquez le modèle, d'abord en simulation.

**Terminal `lab`**

```bash
# Simulation côté serveur, puis application : droits et profils PSA
kubectl apply --dry-run=server -f manifests/rbac.yaml -f manifests/namespaces.yaml
kubectl apply -f manifests/rbac.yaml -f manifests/namespaces.yaml
# Les flux : en recette d'abord, puis en production
kubectl -n campus-recette apply -f manifests/netpol-campus.yaml
kubectl -n campus-prod apply -f manifests/netpol-campus.yaml
kubectl apply -f manifests/netpol-monitoring.yaml
```

**À faire :** posez vous-même quelques questions à RBAC, puis lancez le script de vérification.

**Terminal `lab`**

```bash
P=system:serviceaccount
# Le développeur lit-il les Secrets de production ? L'astreinte peut-elle ouvrir un shell ?
kubectl auth can-i get secrets -n campus-prod --as=$P:personas:developpeur
kubectl auth can-i create pods/exec -n campus-prod --as=$P:personas:astreinte
# Le runner de recette peut-il toucher à la production ?
kubectl auth can-i patch deployments -n campus-prod --as=$P:campus-recette:runner-bitbucket
# Les 14 contrôles : droits, flux réseau et profils
bash scripts/verifier-modele.sh
```

Résultat attendu : `no` trois fois, puis `14/14`.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Choisissez **un** contrôle du script et expliquez quel risque il couvre (Atelier 03).
2. Partie 5 du livrable : quel choix du modèle est le plus discutable ? Quel risque reste ?

</div>

---

## Exercice 3 : Imposer vos règles avec Gatekeeper (25 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Pod Security ne sait pas tout exiger : il accepte une image `latest` ou un pod sans limites. Gatekeeper ajoute **vos** règles.
* Une nouvelle règle se déploie en trois temps : **`dryrun`** (mesurer), **`warn`** (prévenir), **`deny`** (bloquer).

</div>

**À faire :** installez Gatekeeper (une réplique, nœud unique) et exemptez les namespaces système.

**Terminal `lab`**

```bash
helm repo add gatekeeper https://open-policy-agent.github.io/gatekeeper/charts && helm repo update gatekeeper
helm install gatekeeper gatekeeper/gatekeeper -n gatekeeper-system --create-namespace \
  --version 3.20.1 --set replicas=1 --set auditInterval=30
kubectl -n gatekeeper-system rollout status deploy/gatekeeper-controller-manager --timeout=180s
G=manifests/gatekeeper
kubectl apply -f $G/config-exemptions.yaml
```

**À faire :** règle 1, interdire `latest` et l'absence de tag. Lisez sa logique, appliquez-la en `deny`, puis testez.

**Terminal `lab`**

```bash
# La règle, écrite en Rego, et la contrainte qui l'active
cat $G/template-tag-obligatoire.yaml
kubectl apply -f $G/template-tag-obligatoire.yaml
until kubectl get crd campustagobligatoire.constraints.gatekeeper.sh >/dev/null 2>&1; do sleep 2; done
kubectl apply -f $G/contrainte-tag-obligatoire.yaml
# Tests, en simulation : latest refusé, sans tag refusé, tag explicite accepté
kubectl -n campus-prod run t1 --image=nginx:latest --dry-run=server
kubectl -n campus-prod run t2 --image=nginx --dry-run=server
kubectl -n campus-prod run t3 --image=nginx:1.27-alpine --dry-run=server
```

Résultat attendu : `denied the request: [tag-obligatoire] … le tag 'latest' est interdit`, puis `… n'a pas de tag`, puis `pod/t3 created (server dry run)`.

**À faire :** règle 2, `requests` et `limits` obligatoires. Elle casserait le Campus de départ : déployez-la en `dryrun`, lisez l'audit, puis passez en `warn`.

**Terminal `lab`**

```bash
kubectl apply -f $G/template-ressources-obligatoires.yaml
until kubectl get crd campusressourcesobligatoires.constraints.gatekeeper.sh >/dev/null 2>&1; do sleep 2; done
# Mode dryrun : rien n'est bloqué, l'audit compte les objets existants qui violent la règle
cat $G/contrainte-ressources-obligatoires.yaml
kubectl apply -f $G/contrainte-ressources-obligatoires.yaml
sleep 60; kubectl get campusressourcesobligatoires
# Mode warn : le déploiement passe, avec des avertissements
kubectl patch campusressourcesobligatoires ressources-obligatoires --type merge -p '{"spec":{"enforcementAction":"warn"}}'
sleep 10; kubectl -n campus-prod run t4 --image=nginx:1.27-alpine --dry-run=server
```

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Que serait-il arrivé si la règle 2 avait été posée directement en `deny`, et que le nœud avait redémarré ?
2. Quelle règle Gatekeeper ajouteriez-vous en premier dans votre cluster ? (registres autorisés, labels obligatoires, pas de `hostPath`…)

</div>

**À faire :** notez les deux règles dans la partie 5 du livrable, puis **désinstallez Gatekeeper** : il gênerait les ateliers suivants.

**Terminal `lab`**

```bash
kubectl delete constrainttemplates --all
helm uninstall gatekeeper -n gatekeeper-system
kubectl delete crd -l gatekeeper.sh/system=yes
kubectl delete namespace gatekeeper-system
```

---

## À retenir

* Un modèle se **conçoit** en deux matrices (droits, flux), se **traduit** en YAML, se **prouve** par des tests `can-i` et réseau.
* Rôles prédéfinis d'abord (`view`, `edit`), rôles sur mesure pour les besoins précis ; jamais de Secrets en lecture « par confort ».
* Gatekeeper ajoute vos règles à l'admission ; une règle se déploie en `dryrun`, puis `warn`, puis `deny`.

---

## Critères de Validation (Checklist)

- [ ] `verifier-modele.sh` affiche `14/14`.
- [ ] Gatekeeper a refusé une image `latest` et une image sans tag.
- [ ] Vous avez lu l'audit de la règle 2 en `dryrun`.
- [ ] **Livrable :** `~/livrables/MODELE-RBAC-NETPOL.md` a ses matrices remplies et justifiées.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime le modèle et le cluster partagé (Gatekeeper est déjà désinstallé)
kubectl delete -f manifests/rbac.yaml --ignore-not-found
kubectl delete namespace campus-prod campus-recette monitoring personas --ignore-not-found
```
