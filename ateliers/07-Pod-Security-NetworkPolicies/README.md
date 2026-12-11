# Atelier 07 : Durcir les pods et cloisonner le réseau

### Objectifs Pédagogiques :
* **Constater** qu'un pod privilégié prend le contrôle du nœud, puis l'**interdire** avec Pod Security Admission.
* **Déployer** le Campus en profil `restricted` : non-root, sans capabilities, système de fichiers en lecture seule.
* **Prouver** que tout pod joint la base, puis **cloisonner** le réseau avec des NetworkPolicies : tout fermer, puis ouvrir flux par flux.

> Programme Dawan CYB102776-F : Module 3 « Renforcer la sécurité d'un cluster Kubernetes » · Objectif 2 · Durée : 80 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Tout est donné :** les manifests durcis et les NetworkPolicies sont dans `manifests/`. Lisez-les avant de les appliquer.
* L'exercice 1 sort d'un conteneur vers le nœud : sur **votre** machine de lab seulement.

</div>

---

## Contexte Métier

Le Campus tourne, mais rien n'empêche un développeur pressé, ou un attaquant qui a volé ses accès, de lancer un pod `privileged` qui monte le disque du nœud. Et une fois dans un pod, n'importe lequel, tout le cluster est joignable : la base PostgreSQL comprise.

```text
 Pod Security Admission (PSA)                    NetworkPolicies
 « QUEL pod a le droit d'exister ? »              « QUI peut parler à QUI ? »
  label sur le namespace :                         default-deny, puis :
   baseline   : pas de privileged, hostPath…        Traefik ──► frontend ──► backend ──► postgres
   restricted : non-root, drop ALL, seccomp…        (et le DNS)
```

---

## Étape 0 : Repartir d'un Campus non durci (3 min)

**Terminal `lab`**

```bash
cd ~/formation/ateliers/07-Pod-Security-NetworkPolicies
# Supprime un essai précédent, puis redéploie le Campus de départ
kubectl delete namespace campus pirate --ignore-not-found
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
kubectl wait --for=condition=Available deployment --all -n campus --timeout=240s
```

---

## Exercice 1 : S'évader d'un pod (10 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Trois lignes suffisent pour sortir d'un conteneur : `privileged: true`, `hostPID: true`, un volume `hostPath: /`.
* Par défaut, **rien** dans Kubernetes ne les refuse.

</div>

**Terminal `lab`**

```bash
# Le manifest : repérez les trois réglages dangereux
cat manifests/pod-evasion.yaml
kubectl apply -f manifests/pod-evasion.yaml
kubectl wait --for=condition=Ready pod/evasion -n campus --timeout=90s
# Depuis le pod : entre dans le processus 1 du NŒUD, et y affiche le nom de machine et l'utilisateur
kubectl exec -n campus evasion -- nsenter -t 1 -m -u -i -n -p -- sh -c 'hostname; id -un; systemctl is-active k3s'
# Le kubeconfig d'administration du nœud est à portée (on compte la ligne, sans l'afficher)
kubectl exec -n campus evasion -- grep -c client-key-data /noeud/etc/rancher/k3s/k3s.yaml
```

Résultat attendu : `lab`, `root`, `active`, `1`. Depuis un pod, vous êtes root sur le nœud.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Qui, dans votre cluster, peut créer un pod ? Pourrait-il créer celui-ci ?

</div>

---

## Exercice 2 : Imposer un profil de sécurité au namespace (30 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un **label** sur le namespace suffit : l'API server refuse alors les pods non conformes.
* On **simule** d'abord (`--dry-run=server`), on avertit, puis on bloque.

</div>

| Profil | Ce qu'il interdit |
| :--- | :--- |
| `baseline` | `privileged`, `hostPID` / `hostNetwork`, `hostPath`, capabilities dangereuses |
| `restricted` | en plus : root, élévation de privilèges, capabilities non retirées, pas de profil seccomp |

**À faire :** simulez `restricted`, puis bloquez au niveau `baseline` et retentez le pod d'évasion.

**Terminal `lab`**

```bash
# Simulation : que refuserait « restricted » parmi les pods actuels ? (rien n'est modifié)
kubectl label --dry-run=server --overwrite ns campus pod-security.kubernetes.io/enforce=restricted
# Bloque au niveau baseline, avertit au niveau restricted
kubectl label --overwrite ns campus pod-security.kubernetes.io/enforce=baseline pod-security.kubernetes.io/warn=restricted
# Le pod d'évasion est supprimé, puis recréé : refusé
kubectl delete pod evasion -n campus --grace-period=1
kubectl apply -f manifests/pod-evasion.yaml
```

Résultat attendu : `pods "evasion" is forbidden: violates PodSecurity "baseline:latest": host namespaces (hostPID=true), hostPath volumes…`

**À faire :** lisez le manifest durci du backend, puis déployez les trois composants durcis. La base d'abord : le backend y recrée ses tables.

**Terminal `lab`**

```bash
# Le bloc de sécurité du backend
grep -n -A8 "securityContext" manifests/backend-durci.yaml
# Base, frontend, puis backend
kubectl apply -f manifests/postgres-durci.yaml -f manifests/frontend-durci.yaml
kubectl rollout status deployment/campus-postgres -n campus --timeout=120s
kubectl apply -f manifests/backend-durci.yaml
kubectl rollout status deployment/campus-backend -n campus --timeout=240s
# Le backend tourne en 10001 et ne peut pas écrire hors de /tmp ; l'application répond
kubectl exec -n campus deploy/campus-backend -- sh -c 'id -u; touch /app/pirate'
curl -s -o /dev/null -w 'Campus : HTTP %{http_code}\n' localhost:30080/api/dashboard
```

| Réglage du `securityContext` | Ce qu'il empêche |
| :--- | :--- |
| `runAsNonRoot: true`, `runAsUser: 10001` | tourner en root |
| `allowPrivilegeEscalation: false` | regagner des droits par un programme `setuid` |
| `capabilities.drop: ["ALL"]` | utiliser les pouvoirs de root |
| `readOnlyRootFilesystem: true` + `emptyDir` sur `/tmp` | modifier le code, déposer un outil |
| `seccompProfile: RuntimeDefault` | appeler les appels système rares et dangereux |
| `automountServiceAccountToken: false` | voler un jeton d'accès à l'API |

**À faire :** verrouillez en `restricted`, puis testez un pod ordinaire et un Deployment ordinaire.

**Terminal `lab`**

```bash
# Simulation : plus d'avertissement (relancez si un ancien pod s'arrête encore), puis passage réel
kubectl label --dry-run=server --overwrite ns campus pod-security.kubernetes.io/enforce=restricted
kubectl label --overwrite ns campus pod-security.kubernetes.io/enforce=restricted
# Un pod sans securityContext : refusé
kubectl run test-nu -n campus --image=busybox:1.37 -- sleep 60
# Le même dans un Deployment : le Deployment est créé… mais aucun pod
kubectl create deployment test-deploy -n campus --image=busybox:1.37 -- sleep 60
kubectl get deployment test-deploy -n campus
kubectl get events -n campus --field-selector reason=FailedCreate | tail -1
kubectl delete deployment test-deploy -n campus
```

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Le Deployment `test-deploy` a été accepté, mais il a `0/1` pod. Où un développeur verrait-il l'erreur ? Comment la détecter dans votre pipeline ?
2. Lancez `kubectl get ns -L pod-security.kubernetes.io/enforce` sur votre production : combien de namespaces sans profil ?

</div>

---

## Exercice 3 : Cloisonner le réseau (35 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Sans NetworkPolicy, **tout pod de tout namespace** joint la base. k3s applique les NetworkPolicies sans rien installer de plus.
* La méthode : **tout fermer** (`default-deny`), rouvrir le **DNS**, puis chaque flux voulu, dans les deux sens.

</div>

**À faire :** déployez deux pods « intrus », dans `campus` et dans un namespace sans rapport, puis testez la base.

**Terminal `lab`**

```bash
kubectl apply -f manifests/intrus.yaml
kubectl wait --for=condition=Ready pod/intrus -n campus --timeout=60s
kubectl wait --for=condition=Ready pod/intrus -n pirate --timeout=60s
# Le test, réutilisé à chaque étape
tester() {
  for ns in campus pirate; do
    echo -n "intrus de $ns vers la base : "
    kubectl exec -n $ns intrus -- nc -z -w 3 campus-postgres.campus.svc.cluster.local 5432 2>/dev/null && echo OUVERT || echo fermé
  done
}
tester
```

Résultat attendu : `OUVERT` deux fois.

**À faire :** tout fermer (avec le DNS), puis rouvrir les flux du Campus, un fichier à la fois.

**Terminal `lab`**

```bash
# 1. Le socle : tout est interdit, sauf les requêtes DNS
cat manifests/netpol-01-socle.yaml
kubectl apply -f manifests/netpol-01-socle.yaml
sleep 5; tester
curl -s -m 10 -o /dev/null -w 'Campus : HTTP %{http_code}\n' http://localhost/api/dashboard
# 2. Traefik → frontend → backend
kubectl apply -f manifests/netpol-02-web.yaml
# 3. backend → base : une politique de SORTIE pour le backend ET une d'ENTRÉE pour la base
cat manifests/netpol-03-base.yaml
kubectl apply -f manifests/netpol-03-base.yaml
# Le backend repart avec des connexions neuves vers la base
kubectl rollout restart deployment/campus-backend -n campus
kubectl rollout status deployment/campus-backend -n campus --timeout=240s
curl -s -o /dev/null -w 'Campus : HTTP %{http_code}\n' http://localhost/api/dashboard
tester
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
intrus de campus vers la base : fermé
intrus de pirate vers la base : fermé
Campus : HTTP 000 ou 50x   ← après le socle seul : tout est coupé, Campus compris
…
Campus : HTTP 200          ← après les flux 2 et 3
intrus de campus vers la base : fermé
intrus de pirate vers la base : fermé
```

</details>

**À faire :** les NodePorts publient encore la base sur la machine. Refermez-les : le Campus reste accessible par l'Ingress (port 80).

**Terminal `lab`**

```bash
# La base répond encore sur le port 30432 de la machine
nc -zv -w 3 localhost 30432
# Repasse la base et le frontend en ClusterIP
for svc in campus-postgres campus-frontend; do
  kubectl patch svc $svc -n campus --type=json \
    -p '[{"op":"replace","path":"/spec/type","value":"ClusterIP"},{"op":"remove","path":"/spec/ports/0/nodePort"}]'
done
sleep 3; nc -zv -w 3 localhost 30432
curl -s -o /dev/null -w 'Campus par l Ingress : HTTP %{http_code}\n' http://localhost/
```

<div class="admonition warning" markdown>
<p class="admonition-title"><strong>Le piège des labels</strong></p>

Les NetworkPolicies choisissent les pods **par leurs labels**. Qui peut créer un pod avec le label `app.kubernetes.io/name: campus-backend` obtient l'accès à la base. RBAC (Atelier 06) et l'admission (Atelier 08) doivent donc limiter qui crée des pods dans `campus`.

</div>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Pourquoi faut-il **deux** politiques (sortie du backend et entrée de la base) pour un seul flux ?
2. Lancez `kubectl get networkpolicy -A` sur votre production. Quels namespaces n'en ont aucune ?

</div>

---

## À retenir

* Un pod `privileged` avec `hostPath: /` donne **root sur le nœud**. Pod Security Admission l'interdit par un simple **label** de namespace : simuler, avertir, puis `restricted`.
* Un pod `restricted` : non-root, `drop ALL`, pas d'élévation, lecture seule, seccomp, pas de jeton.
* Réseau : **default-deny**, DNS, puis chaque flux voulu ; refermer les NodePorts inutiles.

L'Atelier 08 assemble RBAC et NetworkPolicies en un modèle d'entreprise, et ajoute vos propres règles d'admission avec Gatekeeper.

---

## Critères de Validation (Checklist)

- [ ] Le pod `evasion` est refusé par PSA.
- [ ] Le namespace `campus` est en `enforce=restricted` et le Campus répond.
- [ ] Les deux intrus ne joignent plus la base, et le Campus répond par l'Ingress.
- [ ] Le port 30432 ne répond plus.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime le Campus (labels et NetworkPolicies compris) et le namespace pirate
kubectl delete namespace campus pirate
```
