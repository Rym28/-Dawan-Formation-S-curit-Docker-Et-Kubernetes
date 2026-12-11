# Atelier 10 : Centraliser les journaux de sécurité : audit de l'API server et Loki

### Objectifs Pédagogiques :
* **Activer** le journal d'audit de l'API server de k3s, avec une politique qui trie le bruit et ne recopie jamais un Secret.
* **Enquêter** sur une attaque : qui a lu les Secrets, qui a créé une porte dérobée, quand, depuis où.
* **Centraliser** les journaux des pods et l'audit dans Loki, et les **interroger** après la disparition des preuves locales.

> Programme Dawan CYB102776-F : Module 4 « Intégrer la sécurité Kubernetes dans les pipelines et la supervision » · Objectif 4 · Durée : 45 min
>
> Reprend le Lab 03 (centralisation des logs avec Loki) de la formation, complété par l'audit de l'API server.

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Tout est donné.** L'exercice 1 **redémarre k3s** : les pods continuent de tourner, `kubectl` est indisponible une trentaine de secondes.
* **Gardez Loki installé à la fin** : l'Atelier 11 y envoie ses alertes.

</div>

---

## Contexte Métier

Vendredi, l'équipe de l'Université Horizon découvre un `ClusterRoleBinding` que personne ne reconnaît : il donne tous les droits à un compte de service. Qui l'a créé ? Quand ? Les tableaux de bord montrent du CPU et de la mémoire : aucune réponse. Et les journaux du pod concerné ont disparu avec lui.

```text
  quelqu'un parle à l'API server ──► journal d'audit de k3s ──┐
  un pod écrit ses messages      ──► journaux des pods     ──┼──► Promtail ──► Loki (hors de portée, interrogeable)
                                                              │
                                     un journal qui reste sur la machine attaquée est un journal perdu
```

| Source | Question à laquelle elle répond |
| :--- | :--- |
| **Audit de l'API server** | qui a demandé quoi au cluster, quand, depuis quelle adresse, avec quel résultat |
| **Journaux des pods** | ce que l'application a fait ou subi |
| **Événements** (`kubectl get events`) | ce qui échoue dans le cluster ; effacés au bout d'**une heure** par défaut |

---

## Étape 0 : Lancer Loki (3 min)

Loki démarre pendant l'exercice 1.

**Terminal `lab`**

```bash
# Le Campus de départ et le dossier de l'atelier
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
mkdir -p ~/atelier10 && cp -r ~/formation/ateliers/10-Journaux-Audit-Loki/starter/. ~/atelier10/ && cd ~/atelier10
# Loki (stockage) et Promtail (collecte des journaux des pods ET du fichier d'audit)
helm repo add grafana https://grafana.github.io/helm-charts && helm repo update grafana
helm upgrade --install loki grafana/loki-stack --version 2.10.3 -n monitoring --create-namespace -f loki/valeurs-loki.yaml
```

---

## Exercice 1 : Activer l'audit de l'API server (12 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Par défaut, k3s n'écrit **aucun** journal d'audit : après une intrusion, il n'y a rien à lire.
* Une bonne politique trie : le bruit dehors, les actions sensibles en détail, **jamais** le contenu d'un Secret.

</div>

**À faire :** lisez la politique d'audit, puis le fichier qui l'active.

**Terminal `lab`**

```bash
cat audit/audit-policy.yaml
cat audit/20-audit.yaml
```

| Niveau | Ce qui est écrit | Utilisé pour |
| :--- | :--- | :--- |
| `None` | rien | les sondes de santé, le bruit des composants |
| `Metadata` | qui, quoi, quand, d'où, résultat | les **Secrets** : savoir qui les lit, sans recopier leur valeur |
| `Request` | + le contenu envoyé | création de pods (on y voit `privileged: true`) |
| `RequestResponse` | + la réponse | `kubectl exec`, changements de droits |

**À faire :** installez la politique et redémarrez k3s.

**Terminal `lab`**

```bash
sudo mkdir -p /var/lib/rancher/k3s/server/logs /etc/rancher/k3s/config.yaml.d
sudo install -m 600 audit/audit-policy.yaml /var/lib/rancher/k3s/server/audit-policy.yaml
sudo install -m 644 audit/20-audit.yaml /etc/rancher/k3s/config.yaml.d/20-audit.yaml
sudo systemctl restart k3s
until kubectl get nodes >/dev/null 2>&1; do sleep 2; done
# Le journal existe et grossit
sudo ls -lh /var/lib/rancher/k3s/server/logs/
```

k3s lit `config.yaml`, **puis** tous les fichiers de `config.yaml.d/`. Le `+` de `kube-apiserver-arg+` **ajoute** ces arguments au lieu de remplacer les autres (le chiffrement des Secrets de l'Atelier 06 est conservé).

<details class="tip" markdown>
<summary><strong>Indice : k3s ne redémarre pas</strong></summary>

Lisez l'erreur : `sudo journalctl -u k3s -n 50 --no-pager | grep -i audit`. Pour revenir en arrière : `sudo rm /etc/rancher/k3s/config.yaml.d/20-audit.yaml && sudo systemctl restart k3s`.

</details>

---

## Exercice 2 : Jouer l'attaque, puis enquêter (15 min)

Un attaquant contrôle le pod `campus-postgres` et utilise le jeton de compte de service monté dans ce pod.

**À faire :** jouez les quatre actions, dans l'ordre.

**Terminal `lab`**

```bash
kubectl wait --for=condition=Available deployment --all -n campus --timeout=180s
# La commande de l'attaquant : depuis le pod, lister les Secrets du namespace avec le jeton du pod
VOL='wget -qO- --no-check-certificate --header "Authorization: Bearer $(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" https://kubernetes.default.svc/api/v1/namespaces/campus/secrets'
# 1. Premier essai : refusé (403)
kubectl -n campus exec deploy/campus-postgres -- sh -c "$VOL"
# 2. Avec un accès administrateur volé, il s'ouvre une porte dérobée
kubectl create clusterrolebinding porte-derobee --clusterrole=cluster-admin --serviceaccount=campus:default
# 3. Second essai : les Secrets s'affichent
kubectl -n campus exec deploy/campus-postgres -- sh -c "$VOL" | head -c 200; echo
# 4. Il referme la porte pour effacer sa trace
kubectl delete clusterrolebinding porte-derobee
```

**À faire :** menez l'enquête dans le journal d'audit.

**Terminal `lab`**

```bash
AUDIT=/var/lib/rancher/k3s/server/logs/audit.log
# Qui a touché aux Secrets du Campus ? (sans le nœud, qui les lit pour démarrer les pods)
sudo cat $AUDIT | jq -c 'select(.objectRef.resource=="secrets" and .objectRef.namespace=="campus") | select(.user.username | startswith("system:node") | not)
  | {quand: .requestReceivedTimestamp[11:19], qui: .user.username, verbe: .verb, code: .responseStatus.code, depuis: .sourceIPs[0]}' | tail -4
# Qui a créé puis supprimé la porte dérobée, et au profit de qui ?
sudo cat $AUDIT | jq -c 'select(.objectRef.name=="porte-derobee")
  | {quand: .requestReceivedTimestamp[11:19], qui: .user.username, verbe: .verb, pour: .requestObject.subjects}'
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
{"quand":"07:28:40","qui":"system:serviceaccount:campus:default","verbe":"list","code":403,"depuis":"10.42.0.7"}
{"quand":"07:29:33","qui":"system:serviceaccount:campus:default","verbe":"list","code":200,"depuis":"10.42.0.7"}
{"quand":"07:29:31","qui":"system:admin","verbe":"create","pour":[{"kind":"ServiceAccount","name":"default","namespace":"campus"}]}
{"quand":"07:29:40","qui":"system:admin","verbe":"delete","pour":null}
```

Heures en UTC. Le binding a disparu du cluster, **pas** du journal.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Racontez l'attaque en trois lignes : qui, quoi, quand. Quelle ligne aurait dû déclencher une alerte ?
2. Le binding a été créé par `system:admin`, l'identité du kubeconfig partagé par toute l'équipe. Que vous apprend le journal sur la **personne** ? Que faut-il changer ?

</div>

---

## Exercice 3 : Mettre les traces hors de portée avec Loki (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Promtail collecte les journaux de **tous** les pods, sans modifier les applications, et ici le fichier d'audit.
* Loki indexe les **étiquettes** (namespace, pod, source), pas le texte : il est léger. On l'interroge en **LogQL**.

</div>

**À faire :** créez un pod qui écrit des messages suspects puis s'arrête, et supprimez-le.

**Terminal `lab`**

```bash
kubectl -n campus run generateur --image=alpine:3.20 --restart=Never -- sh -c 'for i in $(seq 1 10); do echo "EVENEMENT $i : tentative d acces suspecte depuis 10.0.0.1"; sleep 1; done'
sleep 15; kubectl -n campus delete pod generateur
```

**À faire :** ouvrez l'accès à Loki sur `lab` seulement, puis interrogez les trois sources.

**Terminal `lab`**

```bash
kubectl -n monitoring rollout status statefulset/loki --timeout=180s
# Loki, accessible sur lab seulement (127.0.0.1), en arrière-plan
kubectl -n monitoring port-forward svc/loki 3100:3100 >/dev/null 2>&1 &
# Attend que Loki soit prêt à répondre (une minute après son installation)
until curl -s localhost:3100/ready | grep -q ready; do sleep 3; done
# Raccourci : une requête LogQL sur la dernière heure, lignes trouvées
logql() { curl -sG http://localhost:3100/loki/api/v1/query_range --data-urlencode "query=$1" --data-urlencode "limit=${2:-5}" --data-urlencode "direction=forward" | jq -r '.data.result[].values[][1]'; }
# 1. Les journaux du pod supprimé
logql '{namespace="campus", pod="generateur"} |= "suspecte"'
# 2. L'audit : la porte dérobée
logql '{job="k3s-audit"} |= "porte-derobee"' | cut -c1-160
```

| Morceau de LogQL | Ce qu'il fait |
| :--- | :--- |
| `{namespace="campus", pod="…"}` | choisit une source par ses étiquettes |
| `\|= "suspecte"` | garde les lignes qui contiennent ce texte |

**À faire :** l'attaquant, root sur la machine, vide le journal d'audit local. Que reste-t-il ?

**Terminal `lab`**

```bash
# VOLONTAIREMENT DESTRUCTEUR — démonstration, sur votre machine de lab
sudo truncate -s 0 /var/lib/rancher/k3s/server/logs/audit.log
sudo grep -c porte-derobee /var/lib/rancher/k3s/server/logs/audit.log
logql '{job="k3s-audit"} |= "porte-derobee"' 50 | wc -l
```

Résultat attendu : `0` dans le fichier, plusieurs lignes dans Loki.

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Ici, Loki tourne sur la **même** machine que k3s. La preuve est-elle vraiment à l'abri ? Que changez-vous en production ?
2. Vous avez déjà Grafana : ajoutez Loki comme source de données, et ces requêtes deviennent des tableaux et des alertes.

</div>

---

## À retenir

* k3s n'écrit **aucun** journal d'audit par défaut : une politique et quelques arguments suffisent. Jamais `Request` ni `RequestResponse` sur les Secrets.
* L'audit répond à **qui a fait quoi** ; une identité partagée (`system:admin`) rend la réponse inutile.
* Un journal qui reste sur la machine attaquée est un journal **perdu** : on centralise (Loki), et on interroge en LogQL.

L'Atelier 11 ajoute ce que l'audit ne voit pas : ce qui se passe **à l'intérieur** d'un conteneur.

---

## Critères de Validation (Checklist)

- [ ] `/var/lib/rancher/k3s/server/logs/audit.log` a existé et contenait la création de `porte-derobee`.
- [ ] Vous avez retrouvé un accès refusé (`403`), puis réussi (`200`), du compte `campus:default`.
- [ ] Loki rend les journaux du pod `generateur` supprimé, et la trace de `porte-derobee` après vidage du fichier local.

---

## Nettoyage

**L'audit reste activé, et Loki reste installé pour l'Atelier 11.**

**Terminal `lab`**

```bash
pkill -f "port-forward svc/loki"
kubectl delete clusterrolebinding porte-derobee --ignore-not-found
kubectl delete namespace campus
cd ~ && rm -rf ~/atelier10
```
