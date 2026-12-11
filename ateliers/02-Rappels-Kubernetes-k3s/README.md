# Atelier 02 : Rappels Kubernetes par la pratique sur k3s

### Objectifs Pédagogiques :
* **Situer** les composants d'un cluster k3s et ses fichiers sensibles (kubeconfig, base, auto-déploiement).
* **Suivre** une requête à travers les objets du Campus : Deployment, pod, label, Service, DNS.
* **Lire** un ConfigMap et un Secret, les journaux et les événements d'un pod.
* **Calculer** le rendu d'un chart Helm avant de l'installer.

> Programme Dawan CYB102776-F : rappels demandés par les stagiaires, prérequis des modules 3 et 4 · Durée : 65 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab` (Atelier 00), ouverte avec `ssh lab`.
* **Tout est donné :** lancez les blocs tels quels et observez. Chaque exercice se termine par une ou deux questions.

</div>

---

## Contexte Métier

L'équipe de l'Université Horizon a monté son cluster k3s en suivant la documentation, et le Campus y tourne. Mais personne ne sait vraiment **où sont les clés** du cluster, ni **comment une requête trouve son chemin** jusqu'à la base. Avant de sécuriser, il faut savoir lire.

```text
 Navigateur ──► NodePort 30080 ──► Service campus-frontend ──► pod frontend (Nginx)
                                                                   │ /api/ relayé
                                     Service campus-backend  ◄─────┘
                                            │ ──► pod backend (Spring Boot)
                                            │        │ jdbc:postgresql://campus-postgres:5432
                                     Service campus-postgres ──► pod postgres (PostgreSQL 16)
```

---

## Étape 0 : Déployer le Campus (2 min)

Le backend met une à deux minutes à démarrer : il démarre pendant l'exercice 1.

**Terminal `lab`**

```bash
# Le nœud du cluster doit être Ready
kubectl get nodes
# Déploie le Campus « tel qu'en production » (volontairement non sécurisé)
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
```

---

## Exercice 1 : Ouvrir le capot de k3s (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* k3s regroupe tout le plan de contrôle dans **un seul processus**, `k3s server` ; la base du cluster est un fichier SQLite.
* Votre kubeconfig contient un **certificat d'administrateur** : qui le copie devient administrateur du cluster.

</div>

**À faire :** listez le nœud, tous les pods, puis le service `k3s`.

**Terminal `lab`**

```bash
# Le nœud, son adresse, son runtime
kubectl get nodes -o wide
# Tous les pods de tous les namespaces : le Campus et les composants ajoutés par k3s
kubectl get pods -A
# Le service systemd de k3s : un seul processus porte tout le plan de contrôle
systemctl status k3s --no-pager | head -8
```

**À faire :** listez les fichiers sensibles de k3s, puis demandez au cluster qui vous êtes.

**Terminal `lab`**

```bash
# Le kubeconfig d'administration (lisible par root seul)
sudo ls -l /etc/rancher/k3s/
# La base du cluster : tous les objets, Secrets compris
sudo ls -lh /var/lib/rancher/k3s/server/db/
# Le dossier d'auto-déploiement : tout fichier posé ici est appliqué au cluster
sudo ls /var/lib/rancher/k3s/server/manifests/
# Votre identité pour l'API server
kubectl auth whoami
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
-rw------- 1 root root 2961 … k3s.yaml
-rw-r--r-- 1 root root 6.1M … state.db
ccm.yaml  coredns.yaml  local-storage.yaml  metrics-server  rolebindings.yaml  runtimes.yaml  traefik.yaml
ATTRIBUTE   VALUE
Username    system:admin
Groups      [system:masters system:authenticated]
```

`system:masters` : le groupe qui a **tous** les droits, sans qu'aucune règle RBAC puisse les limiter.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Qui, dans votre équipe, possède une copie du kubeconfig d'administration de votre k3s ? Où est-elle rangée ?
2. Un attaquant obtient l'écriture dans `/var/lib/rancher/k3s/server/manifests/`. Que peut-il faire, sans jamais utiliser `kubectl` ?

</div>

---

## Exercice 2 : Suivre une requête (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un Service choisit ses pods **par leurs labels** : une faute de frappe suffit à tout couper.
* Dans le cluster, **tout pod peut joindre tout Service** par son nom : le réseau est ouvert par défaut.

</div>

**À faire :** attendez le Campus, puis regardez comment le Service backend trouve son pod.

**Terminal `lab`**

```bash
# Attend que les trois Deployments soient disponibles (3 min au plus)
kubectl wait --for=condition=Available deployment --all -n campus --timeout=180s
# Les pods et leurs labels
kubectl get pods -n campus --show-labels
# Le selector du Service backend, puis les adresses des pods qu'il a choisis
kubectl get service campus-backend -n campus -o jsonpath='{.spec.selector}{"\n"}'
kubectl get endpoints -n campus
```

**À faire :** depuis un pod « outil », appelez le backend par son nom, puis appelez la **base de données**.

**Terminal `lab`**

```bash
# Un pod outil, qui contient curl
kubectl run outil -n campus --image=curlimages/curl:8.11.1 --restart=Never --command -- sleep 3600
kubectl wait --for=condition=Ready pod/outil -n campus --timeout=60s
# L'API du backend, par son nom de Service
kubectl exec -n campus outil -- curl -s campus-backend:8080/api/dashboard; echo
# Le frontend n'a aucune raison de parler à la base : peut-il la joindre ? (« open » = oui)
kubectl exec -n campus deploy/campus-frontend -- nc -zv -w 3 campus-postgres 5432
```

**À faire :** cassez le selector du Service, constatez l'effet, puis réparez en réappliquant le fichier.

**Terminal `lab`**

```bash
# Une faute de frappe dans le selector
kubectl patch service campus-backend -n campus -p '{"spec":{"selector":{"app.kubernetes.io/name":"campus-backnd"}}}'
# Plus aucune adresse derrière le Service, et le Campus répond 502
kubectl get endpoints campus-backend -n campus
curl -s -o /dev/null -w "API via frontend : HTTP %{http_code}\n" localhost:30080/api/dashboard
# Le fichier est la référence : on le réapplique
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml >/dev/null
curl -s -o /dev/null -w "API via frontend : HTTP %{http_code}\n" localhost:30080/api/dashboard
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
{"app.kubernetes.io/name":"campus-backend"}
{"departments":3,"publishedOffers":3,"applications":2,"pendingApplications":1,"acceptedApplications":1}
campus-postgres (10.43.x.x:5432) open
campus-backend   <none>
API via frontend : HTTP 502
API via frontend : HTTP 200
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le pod `outil` et le frontend n'ont aucune raison de parler à la base. Pourquoi peuvent-ils la joindre ? Quel objet Kubernetes l'en empêcherait (Atelier 07) ?
2. Qui, dans votre cluster, a le droit de modifier un Service ?

</div>

---

## Exercice 3 : Configuration, Secrets et diagnostic (10 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un Secret est **encodé** en base64, pas chiffré : qui peut le lire peut le décoder.
* `logs`, `describe`, `events` et `exec` suffisent à diagnostiquer presque tout.

</div>

**Terminal `lab`**

```bash
# Le Secret de la base, tel que l'API le rend
kubectl get secret campus-postgres-secret -n campus -o jsonpath='{.data}{"\n"}'
# Décodé : base64 n'est pas un chiffrement
kubectl get secret campus-postgres-secret -n campus -o jsonpath='{.data.POSTGRES_PASSWORD}' | base64 -d; echo
# Les dernières lignes du journal du backend, puis les événements du namespace
kubectl logs -n campus deploy/campus-backend --tail=5
kubectl get events -n campus --sort-by=.lastTimestamp | tail -5
# Sous quel utilisateur tournent le backend et le frontend ?
kubectl exec -n campus deploy/campus-backend -- id
kubectl exec -n campus deploy/campus-frontend -- id
```

Résultat attendu : le mot de passe `campus_secure_password` en clair ; le backend tourne en `uid=0(root)`, le frontend en `uid=101(nginx)`.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le backend tourne en root. Notez-le : c'est un risque que vous listerez à l'Atelier 03.

</div>

---

## Exercice 4 : Lire un chart Helm avant de l'installer (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un chart, ce sont des **modèles** et des **valeurs**. `helm template` calcule le YAML exact qui serait envoyé au cluster, sans rien envoyer.
* C'est ce rendu qu'on relit et qu'on scanne en sécurité (Atelier 09).

</div>

```text
 campus-chart/
 ├── Chart.yaml    nom et version
 ├── values.yaml   réglages par défaut ──┐
 └── templates/    manifests à trous ────┴─► helm template ──► YAML final ──► (helm install) ──► cluster
```

**Terminal `lab`**

```bash
# Le chart du Campus et ses valeurs par défaut
ls -R ~/formation/campus-app/campus-chart
cat ~/formation/campus-app/campus-chart/values.yaml
# Les objets que produirait le chart
helm template campus ~/formation/campus-app/campus-chart | grep "^kind:"
# Le mot de passe de la base, écrit dans les valeurs par défaut du chart
grep -n -A3 credentials ~/formation/campus-app/campus-chart/values.yaml
```

**À faire :** changez une valeur au moment du rendu, sans modifier le fichier.

**Terminal `lab`**

```bash
# Nombre de répliques de chaque Deployment, avec les valeurs par défaut puis avec la vôtre
helm template campus ~/formation/campus-app/campus-chart | grep "replicas:"
helm template campus ~/formation/campus-app/campus-chart --set backend.replicaCount=3 | grep "replicas:"
```

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le mot de passe est dans `values.yaml`, donc dans Git. Qui peut le lire ? Comment le passer autrement ?
2. Les charts que vous installez depuis Internet : relisez-vous leur rendu avant `helm install` ?

</div>

---

## À retenir

* k3s concentre le plan de contrôle dans **un processus** ; ses fichiers sensibles sont le kubeconfig, la base `state.db` et le dossier `manifests/`.
* Un Service trouve ses pods **par labels** ; par défaut, **tout pod parle à tout pod**.
* Un Secret n'est qu'**encodé** ; le backend du Campus tourne en **root**.
* `helm template` montre ce qui sera vraiment déployé : on relit et on scanne ce rendu.

L'Atelier 03 rassemble ce que vous avez vu : vous listez les risques de cette architecture.

---

## Critères de Validation (Checklist)

- [ ] `kubectl auth whoami` affiche `system:admin`, dans le groupe `system:masters`.
- [ ] Le pod `outil` a joint le backend et le port de la base.
- [ ] Vous avez cassé puis réparé le selector (`HTTP 502`, puis `HTTP 200`).
- [ ] Vous avez décodé le mot de passe de la base.
- [ ] `helm template` liste les objets du chart sans rien installer.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime le Campus et tout ce qu'il contient, pod outil compris
kubectl delete namespace campus
```
