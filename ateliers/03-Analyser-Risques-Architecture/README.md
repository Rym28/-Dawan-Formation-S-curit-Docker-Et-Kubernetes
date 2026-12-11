# Atelier 03 : Analyser une architecture conteneurisée et lister ses risques

### Objectifs Pédagogiques :
* **Observer** le Campus comme un attaquant : depuis l'extérieur, puis depuis un pod compromis.
* **Prouver** chaque risque par une commande et son résultat.
* **Classer** les risques (probabilité × impact) et **choisir** les trois à traiter en premier.

> Programme Dawan CYB102776-F : Module 1 « Comprendre les risques et principes de sécurité des conteneurs » · **Atelier fil rouge du module** · Objectif 1 · Durée : 45 min

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Livrable :** `~/livrables/RISQUES.md`, au moins **8 risques** prouvés. Il sert de point de départ au plan de durcissement de l'Atelier 13.
* **Tout est donné :** chaque exercice fournit les commandes. **C'est vous qui écrivez** le registre : ce que vous constatez, et ce qu'un attaquant en ferait.

</div>

<div class="admonition danger" markdown>
<p class="admonition-title"><strong>Votre machine de lab, et rien d'autre</strong></p>

Sonder des ports, lire des secrets ou abuser de Docker sur un système sans autorisation écrite est un délit (articles 323-1 et suivants du Code pénal). Ici, vous auditez **votre** machine.

</div>

---

## Contexte Métier

Un établissement voisin a été compromis cette semaine : une base exposée, un mot de passe faible, trouvés par un robot en pleine nuit. La direction de l'Université Horizon pose une seule question : « **Et nous ?** » Vous êtes l'auditeur. Votre règle : **un risque sans preuve n'est qu'une opinion**.

```text
        Robot d'attaque (Internet)              Pod compromis (déjà dedans)
                 │ que voit-il ?                        │ que peut-il atteindre ?
                 ▼                                      ▼
 ┌────────────────────────── machine lab ─────────────────────────────────┐
 │  hôte : SSH, Docker, k3s (API server, kubelet)                         │
 │  namespace campus :  frontend ──► backend ──► postgres                 │
 └────────────────────────────────────────────────────────────────────────┘
```

---

## Étape 0 : Préparer l'audit (3 min)

**À faire :** redéployez le Campus, copiez le modèle du livrable, puis lancez en arrière-plan le scan de l'image du backend (vous lirez son résultat à l'exercice 3).

**Terminal `lab`**

```bash
# Le Campus dans son état de départ
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
# Le livrable (--update=none : n'écrase pas une version déjà commencée)
mkdir -p ~/livrables ~/atelier03
cp --update=none ~/formation/ateliers/03-Analyser-Risques-Architecture/starter/RISQUES.md ~/livrables/
# Scan de l'image du backend, en arrière-plan (quelques minutes)
nohup trivy image -q --scanners vuln --severity HIGH,CRITICAL regaieg/campus:backend-1.0.0 > ~/atelier03/scan-backend.txt 2>&1 &
# Attend que le Campus soit prêt
kubectl wait --for=condition=Available deployment --all -n campus --timeout=180s
```

**À faire :** ouvrez le livrable dans un **second** terminal (`ssh lab`, puis `micro ~/livrables/RISQUES.md`) et lisez la ligne d'exemple n° 0. Remplissez le registre **au fil des exercices**.

---

## Exercice 1 : Ce que voit un robot depuis l'extérieur (10 min)

**Terminal `lab`**

```bash
# Les ports en écoute sur la machine, et sur quelles adresses (0.0.0.0 = toutes)
sudo ss -tlnp | awk 'NR>1 {print $4, $6}' | sort -u
# Les Services publiés sur un port de la machine (NodePort)
kubectl get svc -A | grep -E "NodePort|LoadBalancer"
# L'API Kubernetes répond-elle à un inconnu ?
curl -sk https://localhost:6443/version | head -5
```

**À noter dans le registre :** quels services seraient joignables si le pare-feu AWS s'ouvrait par erreur ? Lequel est le plus dangereux ?

---

## Exercice 2 : Ce que peut faire un pod compromis (12 min)

Une faille de l'application donne un shell à l'attaquant dans le backend.

**Terminal `lab`**

```bash
# Sous quel utilisateur tourne-t-il ?
kubectl exec -n campus deploy/campus-backend -- id
# Un jeton d'accès à l'API Kubernetes est-il monté dans le pod ?
kubectl exec -n campus deploy/campus-backend -- ls /var/run/secrets/kubernetes.io/serviceaccount/
# Le système de fichiers est-il modifiable ?
kubectl exec -n campus deploy/campus-backend -- sh -c 'touch /app-modifiee && echo "écriture possible"'
# A-t-il une limite de mémoire ?
kubectl get deploy campus-backend -n campus -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'
# Le frontend, compromis lui aussi, peut-il joindre la base ? (« open » = oui)
kubectl exec -n campus deploy/campus-frontend -- nc -zv -w 3 campus-postgres 5432
# Existe-t-il des NetworkPolicies ?
kubectl get networkpolicy -A
```

**À noter dans le registre :** root, jeton monté, système de fichiers modifiable, absence de limites, réseau ouvert. Pour chacun : qu'en fait l'attaquant ?

---

## Exercice 3 : Secrets, images et hôte Docker (10 min)

**Terminal `lab`**

```bash
# Le mot de passe de la base : dans le Secret (encodé, pas chiffré)…
kubectl get secret campus-postgres-secret -n campus -o jsonpath='{.data.POSTGRES_PASSWORD}' | base64 -d; echo
# … dans les variables d'environnement du backend…
kubectl exec -n campus deploy/campus-backend -- env | grep -i password
# … et dans les valeurs du chart Helm, donc dans Git
grep -rn "password" ~/formation/campus-app/campus-chart/values.yaml
# Les images utilisées : tag ou digest ?
kubectl get pods -n campus -o jsonpath='{range .items[*]}{.spec.containers[0].image}{"\n"}{end}'
# Le bilan du scan lancé à l'étape 0 (relancez dans une minute s'il est vide)
grep "^Total" ~/atelier03/scan-backend.txt
# Qui peut piloter Docker, donc devenir root sur la machine ?
getent group docker
```

**À noter dans le registre :** le chemin du mot de passe, les images par tag, le nombre de failles HIGH et CRITICAL, le groupe `docker`.

<div class="admonition info" markdown>
<p class="admonition-title"><strong>Les référentiels</strong></p>

Ces constats correspondent aux **CIS Benchmarks** : CIS Docker (§4 images, §5 exécution des conteneurs), CIS Kubernetes (§5.1 RBAC et comptes de service, §5.2 sécurité des pods, §5.3 NetworkPolicies, §5.4 Secrets). Pour k3s, le *CIS Hardening Guide* de <https://docs.k3s.io/security> dit quoi régler. Vous mesurerez votre écart au benchmark à l'Atelier 13.

</div>

---

## Exercice 4 : Prioriser face à un attaquant automatisé (15 min)

```text
 Balayer ───► Reconnaître ───► Choisir l'attaque ───► Exploiter ───► Rebondir
 tout Internet  logiciel,       CVE connue, mot de     essais en        jeton, secrets,
 en continu     version         passe par défaut       parallèle        réseau interne
               ◄─────────── ce que l'IA accélère : des heures, plus des semaines ──────────►
```

**À faire :** dans `RISQUES.md` :

1. Notez P et I pour chaque risque, calculez P×I et la priorité.
2. Choisissez les **trois** risques à traiter en premier, avec une première mesure en une phrase.
3. Répondez à la partie 4 : qu'un robot trouverait-il d'abord ?

**À faire :** présentez vos trois priorités à votre voisin en deux minutes. Avez-vous choisi les mêmes ? Pourquoi ?

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Parmi vos trois priorités, lesquelles existent aussi dans **votre** cluster de production ?
2. Une CVE critique est publiée sur l'image du backend. Combien de temps vous faudrait-il aujourd'hui pour livrer une image corrigée ?

</div>

---

## À retenir

* Un audit regarde **de l'extérieur** (ce qui est exposé) et **de l'intérieur** (ce que permet un pod compromis).
* Un risque se **prouve** par une commande ; il se **classe** par probabilité × impact.
* Les attaques automatisées réduisent le délai entre une faille publiée et son exploitation : l'exposition minimale et la vitesse de correction deviennent prioritaires.

Les ateliers suivants traitent ces risques un par un : images et Docker (module 2), cluster (module 3), pipeline et détection (module 4).

---

## Critères de Validation (Checklist)

- [ ] `~/livrables/RISQUES.md` contient au moins **8 risques**, chacun avec sa commande de preuve.
- [ ] Chaque risque a un vecteur, une probabilité, un impact et une priorité.
- [ ] Les trois priorités sont choisies et justifiées.

---

## Nettoyage

**Terminal `lab`**

```bash
# Supprime les fichiers de travail ; GARDEZ ~/livrables/RISQUES.md
rm -rf ~/atelier03
kubectl delete namespace campus
```
