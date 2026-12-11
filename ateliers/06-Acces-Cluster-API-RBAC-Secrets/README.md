# Atelier 06 : Protéger l'accès au cluster : API server, RBAC, comptes de service et Secrets

### Objectifs Pédagogiques :
* **Vérifier** comment l'API server de k3s accueille un inconnu, et ce que vaut le kubeconfig d'administration.
* **Exploiter**, puis **corriger**, le jeton d'un pod combiné à un binding `cluster-admin` oublié.
* **Donner** un accès en lecture seule à un développeur, et le **prouver** avec `kubectl auth can-i`.
* **Chiffrer** les Secrets dans la base de k3s, et le **prouver** en lisant la base.

> Programme Dawan CYB102776-F : Module 3 « Renforcer la sécurité d'un cluster Kubernetes » · Objectif 2 · Durée : 70 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Tout est donné.** L'exercice 4 **redémarre k3s** : les pods continuent de tourner, `kubectl` est indisponible une trentaine de secondes.

</div>

---

## Contexte Métier

Lundi matin, l'hébergeur de l'Université Horizon signale 4 000 tentatives de connexion sur le port 6443 du cluster. Personne ne sait dire qui a accès à l'API, ni avec quels droits. En cherchant, l'équipe tombe sur un binding `debug-campus`, créé « pour dépanner » il y a six mois.

```text
       qui ?                         l'API server vérifie…                    et stocke dans
  kubectl (certificat)  ──┐      1. qui êtes-vous ?   (authentification)
  pod (jeton de compte  ──┼──►   2. avez-vous le droit ? (RBAC)       ──►   la base de k3s
   de service)            │      3. la demande est-elle admise ?            (Secrets compris)
  robot (rien)          ──┘         (admission, Atelier 08)
```

---

## Étape 0 : Préparer le Campus (2 min)

**Terminal `lab`**

```bash
# Le Campus de départ, et le dossier de l'atelier
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
kubectl wait --for=condition=Available deployment --all -n campus --timeout=180s
cd ~/formation/ateliers/06-Acces-Cluster-API-RBAC-Secrets
```

---

## Exercice 1 : L'API server vue par un attaquant (10 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* k3s refuse les requêtes anonymes : un robot reçoit `401`.
* Le kubeconfig d'administration contient un certificat du groupe `system:masters`, valable un an, **impossible à révoquer** : il se protège comme une clé root.

</div>

**Terminal `lab`**

```bash
# Où écoute l'API server (6443) et le kubelet (10250) : sur toutes les interfaces
sudo ss -tlnp | grep -E ':6443|:10250'
# Une requête anonyme, comme celle d'un robot
curl -sk -o /dev/null -w 'requête anonyme : HTTP %{http_code}\n' https://127.0.0.1:6443/api
# L'identité contenue dans votre kubeconfig, et sa date de fin
kubectl config view --raw -o jsonpath='{.users[0].user.client-certificate-data}' | base64 -d | openssl x509 -noout -subject -enddate
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
LISTEN 0  4096   *:6443    *:*   users:(("k3s-server",…))
LISTEN 0  4096   *:10250   *:*   users:(("k3s-server",…))
requête anonyme : HTTP 401
subject=O = system:masters, CN = system:admin
notAfter=… (un an après l'installation)
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Sur votre machine, qu'est-ce qui empêche Internet d'atteindre le port 6443 ? Et sur votre production ?
2. Ce kubeconfig est copié dans une variable Bitbucket. Que faites-vous le jour où un développeur quitte l'équipe ?

</div>

---

## Exercice 2 : Le jeton du pod et le binding oublié (25 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Chaque pod reçoit par défaut un **jeton** pour parler à l'API. Seul, il ne donne presque rien.
* Combiné à un seul binding trop large, il donne **tout le cluster**. La correction : un compte dédié, sans jeton monté, sans droit.

</div>

**À faire :** dans le backend, volez le jeton et tentez de lire les Secrets du namespace système.

**Terminal `lab`**

```bash
# Le jeton est monté dans le pod
kubectl exec -n campus deploy/campus-backend -- ls /var/run/secrets/kubernetes.io/serviceaccount
# Avec ce jeton, depuis le pod : la liste des Secrets de kube-system
kubectl exec -n campus deploy/campus-backend -- sh -c '
  SA=/var/run/secrets/kubernetes.io/serviceaccount
  curl -s --cacert $SA/ca.crt -H "Authorization: Bearer $(cat $SA/token)" \
    https://kubernetes.default.svc/api/v1/namespaces/kube-system/secrets' | jq -r '.message // .items[].metadata.name'
```

Résultat attendu : `secrets is forbidden: User "system:serviceaccount:campus:default" cannot list…`. Le compte `default` n'a pas de droits.

**À faire :** créez le binding « de dépannage », puis rejouez exactement la même attaque.

**Terminal `lab`**

```bash
# VOLONTAIREMENT NON SÉCURISÉ — démonstration : cluster-admin pour le compte default de campus
kubectl create clusterrolebinding debug-campus --clusterrole=cluster-admin --serviceaccount=campus:default
# La même attaque
kubectl exec -n campus deploy/campus-backend -- sh -c '
  SA=/var/run/secrets/kubernetes.io/serviceaccount
  curl -s --cacert $SA/ca.crt -H "Authorization: Bearer $(cat $SA/token)" \
    https://kubernetes.default.svc/api/v1/namespaces/kube-system/secrets' | jq -r '.message // .items[].metadata.name'
```

Résultat attendu : la liste des Secrets du système, dont `k3s-serving` (le certificat et la clé du serveur).

**À faire :** détectez le problème comme un auditeur, sans passer par le pod.

**Terminal `lab`**

```bash
# Le compte default de campus peut-il lire les Secrets de kube-system ?
kubectl auth can-i list secrets -n kube-system --as=system:serviceaccount:campus:default
# Tous les bindings qui donnent cluster-admin, et à qui
kubectl get clusterrolebindings -o wide | grep -w cluster-admin
```

**À faire :** corrigez : supprimez le binding, donnez au backend son propre compte, sans jeton monté.

**Terminal `lab`**

```bash
# 1. Supprime le binding
kubectl delete clusterrolebinding debug-campus
# 2. Un compte dédié au backend, sans droit et sans montage de jeton
cat manifests/sa-campus-backend.yaml
kubectl apply -f manifests/sa-campus-backend.yaml
# 3. Le backend l'utilise
kubectl patch deployment campus-backend -n campus --type merge \
  -p '{"spec":{"template":{"spec":{"serviceAccountName":"campus-backend","automountServiceAccountToken":false}}}}'
# 4. Plus de jeton automatique pour le compte default non plus
kubectl patch serviceaccount default -n campus -p '{"automountServiceAccountToken":false}'
kubectl rollout status deployment/campus-backend -n campus --timeout=180s
```

**À faire :** vérifiez.

**Terminal `lab`**

```bash
# Plus de jeton dans le pod
kubectl exec -n campus deploy/campus-backend -- ls /var/run/secrets/kubernetes.io/serviceaccount
# Le compte default ne lit plus les Secrets
kubectl auth can-i list secrets -n kube-system --as=system:serviceaccount:campus:default
# Le Campus fonctionne toujours
curl -s -o /dev/null -w 'Campus : HTTP %{http_code}\n' localhost:30080/api/dashboard
```

Résultat attendu : `No such file or directory`, `no`, `Campus : HTTP 200`.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Lancez `kubectl get clusterrolebindings -o wide | grep -w cluster-admin` sur **votre** cluster de production (sans rien changer). Savez-vous justifier chaque ligne ?
2. Lesquelles de vos applications ont réellement besoin de parler à l'API Kubernetes ?

</div>

---

## Exercice 3 : Un accès en lecture seule pour un développeur (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* RBAC = **qui** (compte) + **quoi** (Role : ressources et verbes) + **où** (namespace), reliés par un **RoleBinding**.
* `kubectl auth can-i --as` vérifie un droit sans se connecter avec le compte.

</div>

**Terminal `lab`**

```bash
# Le fichier : un compte, un Role de lecture, une liaison
cat starter/rbac-dev-lecteur.yaml
kubectl apply -f starter/rbac-dev-lecteur.yaml
# Quatre questions à RBAC, au nom du développeur
for q in "list pods -n campus" "get secrets -n campus" "delete pods -n campus" "list pods -n kube-system"; do
  echo -n "$q : "; kubectl auth can-i $q --as=system:serviceaccount:campus:dev-lecteur
done
```

**À faire :** remettez-lui un accès de deux heures, et jouez le développeur.

**Terminal `lab`**

```bash
# Un jeton de deux heures pour dev-lecteur, l'adresse de l'API et son autorité de certification
TOKEN=$(kubectl create token dev-lecteur -n campus --duration=2h)
SERVER=$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
kubectl config view --raw --minify -o jsonpath='{.clusters[0].cluster.certificate-authority-data}' | base64 -d > /tmp/ca.crt
# « dev » : kubectl SANS votre kubeconfig d'administrateur, avec le seul jeton du développeur
dev() { kubectl --kubeconfig=/dev/null --server="$SERVER" --certificate-authority=/tmp/ca.crt --token="$TOKEN" "$@"; }
# Le développeur lit les pods, puis tente de lire les Secrets et d'entrer dans un pod
dev get pods -n campus
dev get secrets -n campus
dev exec -n campus deploy/campus-backend -- id
unset TOKEN; rm -f /tmp/ca.crt
```

<details class="example" markdown>
<summary><strong>Résultat attendu</strong></summary>

```text
list pods -n campus : yes
get secrets -n campus : no
delete pods -n campus : no
list pods -n kube-system : no
NAME                  READY   STATUS    …
campus-backend-…      1/1     Running   …
Error from server (Forbidden): secrets is forbidden: User "system:serviceaccount:campus:dev-lecteur" cannot list resource "secrets" …
Error from server (Forbidden): … cannot create resource "pods/exec" …
```

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Pourquoi ce jeton expire-t-il au bout de deux heures, alors que le certificat d'administration dure un an ?

</div>

---

## Exercice 4 : Chiffrer les Secrets dans la base de k3s (20 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Par défaut, k3s range les Secrets **en clair** dans sa base : une sauvegarde volée suffit.
* Un réglage, `secrets-encryption`, les chiffre ; les Secrets déjà créés doivent être **réécrits**.

</div>

**À faire :** lisez le mot de passe de la base du Campus **directement dans le fichier** de k3s, sans passer par l'API.

**Terminal `lab`**

```bash
# Le script lit la base SQLite de k3s en lecture seule
sudo bash scripts/lire-secret-brut.sh campus campus-postgres-secret
```

Résultat attendu : `campus_secure_password` apparaît dans les textes lisibles.

**À faire :** activez le chiffrement, redémarrez k3s, réécrivez les Secrets, puis relisez la base.

**Terminal `lab`**

```bash
# Ajoute le réglage à la configuration de k3s (sans écraser l'existant)
sudo grep -qs '^secrets-encryption:' /etc/rancher/k3s/config.yaml || echo 'secrets-encryption: true' | sudo tee -a /etc/rancher/k3s/config.yaml
# Redémarre k3s et attend l'API
sudo systemctl restart k3s
until kubectl get nodes >/dev/null 2>&1; do sleep 3; done
# L'état du chiffrement (on attend que le serveur réponde)
until sudo k3s secrets-encrypt status 2>/dev/null; do sleep 3; done
# Réécrit tous les Secrets : l'API server les enregistre chiffrés
kubectl get secrets -A -o json | kubectl replace -f - > /dev/null; echo "Secrets réécrits"
# Relit la base
sudo bash scripts/lire-secret-brut.sh campus campus-postgres-secret
# Par l'API, rien ne change pour qui a le droit
kubectl get secret campus-postgres-secret -n campus -o jsonpath='{.data.POSTGRES_PASSWORD}' | base64 -d; echo
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
Encryption Status: Enabled
…
Secrets réécrits
Début de la valeur : b'k8s:enc:aescbc:v1:aescbckey:\x8f\x1a…'
Textes lisibles     : ['k8s:enc:aescbc:v1:aescbckey:']
campus_secure_password
```

Un message `Conflict` sur `k3s-serving` est sans gravité : k3s vient de réécrire ce Secret lui-même, donc déjà chiffré.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. La clé de chiffrement est dans `/var/lib/rancher/k3s/server/cred/encryption-config.json`, sur la même machine. Contre quoi le chiffrement protège-t-il, et contre quoi ne protège-t-il pas ?
2. Sur votre k3s à plusieurs serveurs, sur quelles machines faut-il activer ce réglage ?

</div>

---

## À retenir

* L'API server **authentifie** (k3s refuse l'anonyme), **autorise** (RBAC), puis **admet**. Le kubeconfig d'administration est une clé root, non révocable.
* Un pod n'a besoin d'un jeton que s'il parle à l'API : sinon, **compte dédié, sans montage, sans droit**. Un binding `cluster-admin` se justifie ligne par ligne.
* Un accès humain : **Role** limité au namespace, sans Secrets, jeton **court**.
* `secrets-encryption: true`, puis **réécrire** les Secrets existants.

L'Atelier 07 s'occupe de ce qui reste ouvert : ce qu'un pod peut faire sur son nœud, et qui il peut joindre sur le réseau.

---

## Critères de Validation (Checklist)

- [ ] Vous avez lu les Secrets de `kube-system` avec le jeton du pod, puis l'avez rendu impossible.
- [ ] Le backend tourne sous le compte `campus-backend`, sans jeton monté.
- [ ] `dev-lecteur` lit les pods de `campus`, mais ni les Secrets, ni `kube-system`.
- [ ] La base de k3s ne montre plus `campus_secure_password` en clair.

---

## Nettoyage

Le chiffrement des Secrets **reste activé** : c'est le bon réglage.

**Terminal `lab`**

```bash
# Supprime le binding (au cas où) et le Campus, comptes et rôles compris
kubectl delete clusterrolebinding debug-campus --ignore-not-found
kubectl delete namespace campus
```
