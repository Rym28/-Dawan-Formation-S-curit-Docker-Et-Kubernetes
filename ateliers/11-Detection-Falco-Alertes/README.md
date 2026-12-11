# Atelier 11 : Détecter une intrusion : Falco et alertes

### Objectifs Pédagogiques :
* **Installer** Falco, qui observe les appels système de chaque conteneur, et **déclencher** des alertes réalistes : shell, lecture de `/etc/shadow`, outil réseau, pod privilégié.
* **Lire** une règle de détection propre à votre application, et la voir passer en `Critical`.
* **Router** les alertes : toutes vers Loki et une interface web, les seules critiques vers un webhook (Discord, Slack, Teams).

> Programme Dawan CYB102776-F : Module 4 « Intégrer la sécurité Kubernetes dans les pipelines et la supervision » · Objectif 4 · Durée : 60 min
>
> Reprend le Lab 05 (alertes sur comportements anormaux) de la formation. Le Lab 04 (Prometheus et Grafana) reste disponible en bonus.

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`. **Deux terminaux** : un pour attaquer, un pour regarder les alertes.
* **Tout est donné.** Les « attaques » sont des commandes inoffensives qui **ressemblent** à ce que ferait un intrus.

</div>

---

## Contexte Métier

Les deux équipes de l'Université Horizon ont déjà des tableaux de bord : CPU, mémoire, erreurs. Elles demandent maintenant de **vrais outils de détection d'intrusion**. Les journaux de l'Atelier 10 disent qui a parlé à l'API ; ils ne voient pas un attaquant qui, une fois dans un pod, ouvre un shell, lit des mots de passe et scanne le réseau.

```text
  processus dans un pod ──► appels système ──► noyau ──► Falco (sonde eBPF, sur chaque nœud)
   (shell, nc, cat…)                                          │ règles : « ceci est anormal »
                                                              ▼
                                                     Falcosidekick ──► Loki, interface web     (tout)
                                                                   └─► webhook (Discord…)      (Critical seulement)
```

Falco **détecte**, il ne bloque pas. Et sans règle, pas d'alerte.

---

## Étape 0 : Installer Falco (5 min)

**Terminal `lab`**

```bash
# Le Campus de départ et les fichiers de l'atelier
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
mkdir -p ~/atelier11 && cp -r ~/formation/ateliers/11-Detection-Falco-Alertes/{starter,manifests}/. ~/atelier11/ && cd ~/atelier11
# Loki (déjà là si vous avez fait l'Atelier 10 : la commande ne change rien)
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update
helm upgrade --install loki grafana/loki-stack --version 2.10.3 -n monitoring --create-namespace -f valeurs-loki.yaml
# Un mot de passe aléatoire pour l'interface des alertes, lisible par vous seul
(umask 077; openssl rand -hex 8 > mdp-ui)
# Falco, avec les règles du Campus, son routeur d'alertes et l'interface
helm upgrade --install falco falcosecurity/falco --version 9.2.2 -n falco --create-namespace \
  -f valeurs-falco.yaml --set-file 'customRules.regles-campus\.yaml=regles-campus.yaml' \
  --set falcosidekick.webui.user="admin:$(cat mdp-ui)"
kubectl -n falco rollout status daemonset/falco --timeout=240s
```

| Réglage de `valeurs-falco.yaml` | Ce qu'il fait |
| :--- | :--- |
| `driver.kind: modern_ebpf` | écoute le noyau sans module à compiler |
| règles `incubating` | ajoute des règles plus récentes : outils réseau, gestionnaires de paquets, pods privilégiés |
| `rule_matching: all` | une action peut déclencher plusieurs règles, dont les vôtres |
| `falcosidekick.config.loki` | chaque alerte part dans Loki |

---

## Exercice 1 : Déclencher et lire des alertes (25 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Un intrus peut effacer des journaux, pas agir sans appels système : Falco le voit.
* Chaque alerte donne la **règle**, la **gravité**, la **commande exacte** et le **pod**.

</div>

**À faire :** dans un **second** terminal (`ssh lab`), laissez tourner l'affichage des alertes du Campus.

**Terminal `lab`** (second terminal)

```bash
# Les alertes du namespace campus, en continu : heure, gravité, règle, pod
kubectl -n falco logs daemonset/falco -c falco -f --since=1m \
  | jq -rR --unbuffered 'fromjson? | select(.output_fields["k8s.ns.name"]=="campus") | [.time[11:19], .priority, .rule, .output_fields["k8s.pod.name"]] | @tsv'
```

**À faire :** dans le premier terminal, jouez l'attaquant qui a pris le pod `campus-postgres`, une action à la fois, en regardant le second terminal.

**Terminal `lab`**

```bash
# 1. Il ouvre un shell interactif (tapez « exit » pour en sortir)
kubectl -n campus exec -it deploy/campus-postgres -- sh
```

```bash
# 2. Il lit les empreintes de mots de passe du système
kubectl -n campus exec deploy/campus-postgres -- cat /etc/shadow > /dev/null
# 3. Il utilise le gestionnaire de paquets, pour installer ses outils
kubectl -n campus exec deploy/campus-postgres -- apk info > /dev/null
# 4. Il cherche quels ports répondent chez un voisin : un scan interne
kubectl -n campus exec deploy/campus-postgres -- sh -c 'for p in 22 443 8080; do nc -z -w 1 campus-backend $p && echo "port $p : ouvert"; done'
# 5. Il dépose un fichier dans /etc
kubectl -n campus exec deploy/campus-postgres -- touch /etc/porte-derobee
# 6. Il lance un pod privilégié, pour sortir vers le nœud
cat pod-privilegie.yaml
kubectl apply -f pod-privilegie.yaml
```

<details class="example" markdown>
<summary><strong>Résultat attendu (second terminal, extrait)</strong></summary>

```text
07:29:30	Notice	Terminal shell in container	campus-postgres-…
07:29:22	Warning	Read sensitive file untrusted	campus-postgres-…
07:29:23	Error	Launch Package Management Process in Container	campus-postgres-…
07:29:27	Notice	Launch Suspicious Network Tool in Container	campus-postgres-…
07:29:27	Critical	Campus - Outil de reconnaissance reseau	campus-postgres-…
07:29:28	Error	Campus - Ecriture sous etc	campus-postgres-…
07:32:41	Informational	Launch Privileged Container	pod-privilegie
```

Rien ? Attendez une dizaine de secondes : juste après son démarrage, Falco relève encore les informations des pods.

</details>

| Action | Règle | Ce qu'elle trahit |
| :--- | :--- | :--- |
| shell interactif | `Terminal shell in container` | quelqu'un travaille **dans** le conteneur |
| `/etc/shadow` | `Read sensitive file untrusted` | recherche d'identifiants |
| `apk` | `Launch Package Management Process in Container` | l'image change en cours d'exécution |
| `nc` | `Launch Suspicious Network Tool…` et **`Campus - Outil de reconnaissance reseau`** | exploration du réseau interne |
| fichier dans `/etc` | **`Campus - Ecriture sous etc`** | persistance, configuration détournée |
| pod privilégié | `Launch Privileged Container` | tentative de sortie vers le nœud |

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Vos sauvegardes lancent `kubectl exec … pg_dump` chaque nuit. Quelle règle sonnera ? Que faire d'une règle qui sonne toutes les nuits pour rien ?
2. Lesquelles de ces actions auraient été **empêchées** par le durcissement des Ateliers 07 et 08 ?

</div>

---

## Exercice 2 : Lire une règle écrite pour le Campus (10 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Les règles livrées avec Falco sont génériques. **Votre** application rend certaines actions évidemment anormales : écrivez-les, en `Critical`.

</div>

**Terminal `lab`**

```bash
cat regles-campus.yaml
```

| Brique | Ce qu'elle veut dire |
| :--- | :--- |
| `list: campus_outils_reseau` | les programmes qu'aucun pod du Campus ne lance jamais |
| `spawned_process and container` | un programme vient de démarrer, dans un conteneur |
| `k8s.ns.name = "campus"` | seulement dans le namespace du Campus |
| `%proc.cmdline`, `%k8s.pod.name` | la commande complète et le pod, dans le message |
| `priority: CRITICAL` | assez grave pour réveiller quelqu'un |

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. La règle cherche un programme nommé `nc`. Comment un attaquant y échapperait-il ? Quel contrôle de l'Atelier 07 rendrait ce scan inutile de toute façon ?
2. Quelle règle écririez-vous pour **votre** application ?

</div>

---

## Exercice 3 : Router les alertes (15 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Une alerte que personne ne reçoit ne sert à rien ; une alerte toutes les cinq minutes non plus. On garde **tout** dans Loki, on **route** seulement le grave.

</div>

**À faire :** retrouvez les alertes dans Loki.

**Terminal `lab`**

```bash
kubectl -n monitoring port-forward svc/loki 3100:3100 >/dev/null 2>&1 &
until curl -s localhost:3100/ready | grep -q ready; do sleep 3; done
curl -sG http://localhost:3100/loki/api/v1/query_range --data-urlencode 'query={source="syscall", priority="Critical"}' \
  --data-urlencode 'limit=3' | jq -r '.data.result[].values[][1]' | cut -c1-160
```

**À faire :** déployez un récepteur de test (il joue le rôle de Discord ou Teams), et branchez-y les seules alertes `critical`.

**Terminal `lab`**

```bash
kubectl apply -f recepteur-webhook.yaml
kubectl -n falco rollout status deployment/recepteur-alertes --timeout=90s
cat valeurs-webhook.yaml
helm upgrade falco falcosecurity/falco --version 9.2.2 -n falco --reuse-values -f valeurs-webhook.yaml
kubectl -n falco rollout status deployment/falco-falcosidekick --timeout=90s
# Une action « Warning », puis une action « Critical »
kubectl -n campus exec deploy/campus-postgres -- cat /etc/shadow > /dev/null
kubectl -n campus exec deploy/campus-postgres -- nc -z -w 1 campus-backend 8080
# Ce que le récepteur a reçu
sleep 5; kubectl -n falco logs deployment/recepteur-alertes | grep -oE 'Campus - [A-Za-z ]+|Read sensitive file untrusted' | sort | uniq -c
```

Résultat attendu : seule `Campus - Outil de reconnaissance reseau` est arrivée. La lecture de `/etc/shadow` reste dans Loki, sans déranger personne.

**À faire (facultatif) :** ouvrez l'interface des alertes depuis votre PC.

**Terminal `lab`**

```bash
cat ~/atelier11/mdp-ui
kubectl -n falco port-forward svc/falco-falcosidekick-ui 2802:2802 >/dev/null 2>&1 &
```

**PC (PowerShell)**, dans une nouvelle fenêtre : `ssh -N -L 2802:localhost:2802 lab`, puis **navigateur** : `http://localhost:2802`, utilisateur `admin`.

<details class="tip" markdown>
<summary><strong>Chez vous : envoyer vers Discord, Slack ou Teams</strong></summary>

L'adresse d'un webhook est un **secret** : qui la connaît peut écrire dans votre salon. Ne l'écrivez dans aucun fichier du dépôt.

```bash
# Saisit l'adresse sans l'afficher ni la garder dans l'historique
read -rsp "Adresse du webhook : " URL; echo
helm upgrade falco falcosecurity/falco --version 9.2.2 -n falco --reuse-values \
  --set falcosidekick.config.discord.webhookurl="$URL" --set falcosidekick.config.discord.minimumpriority=critical
unset URL
```

`slack.webhookurl` et `teams.webhookurl` existent aussi.

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Choisissez **trois** alertes de cet atelier qui doivent réveiller quelqu'un la nuit. Pour chacune : qui la reçoit, et quel est son premier geste ?

</div>

---

## À retenir

* Trois regards complémentaires : l'**audit** (qui parle à l'API), les **journaux** (ce que fait l'application), **Falco** (ce que fait un processus dans un pod).
* Sans règle, pas d'alerte : ajoutez celles que **votre** application rend évidentes.
* Tout dans Loki ; vers les humains, **peu** d'alertes, mais des vraies, vers quelqu'un qui sait quoi faire.

---

## Critères de Validation (Checklist)

- [ ] Vous avez vu passer un shell, une lecture de `/etc/shadow`, un outil réseau et un pod privilégié.
- [ ] La règle `Campus - Outil de reconnaissance reseau` s'est déclenchée en `Critical`.
- [ ] Le récepteur de webhook a reçu l'alerte critique, et pas l'avertissement.

---

## Nettoyage

Falco et Loki occupent la mémoire : on les retire.

**Terminal `lab`**

```bash
pkill -f "port-forward svc/"
helm uninstall falco -n falco; helm uninstall loki -n monitoring
kubectl delete namespace falco monitoring campus
cd ~ && rm -rf ~/atelier11
```
