# Atelier 13 : Construire un plan de durcissement par étapes

### Objectifs Pédagogiques :
* **Mesurer** l'état de sécurité d'un cluster k3s : benchmark CIS (kube-bench), failles des images déployées (`trivy k8s`), indicateurs maison, retard de version.
* **Corriger** un écart CIS et trois « quick wins », puis **remesurer** : une amélioration se prouve.
* **Préparer** une mise à jour de k3s par une sauvegarde vérifiée.
* **Rédiger** le plan de durcissement par vagues de **votre** environnement, avec responsables, preuves et rituels.

> Programme Dawan CYB102776-F : Module 5 « Limiter l'impact d'une compromission et améliorer en continu » · **Atelier fil rouge final** · Objectifs 1 à 4 · Durée : 120 min, puis 45 min de restitution

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Prérequis et modalités</strong></p>

* **Environnement :** votre machine `lab`, ouverte avec `ssh lab`.
* **Livrable :** `~/livrables/PLAN-DURCISSEMENT.md`. Il s'appuie sur vos livrables précédents (`RISQUES.md`, politique d'analyse, modèle RBAC, chaîne de contrôle). Si vous n'avez pas `RISQUES.md`, l'étape 0 copie un exemple.
* **Tout est donné** dans les exercices 1 et 2. **L'exercice 3 est à vous** : il n'a pas de solution toute faite.
* L'exercice 2 **redémarre k3s** une fois.

</div>

---

## Contexte Métier

Fin de la formation. L'équipe de l'Université Horizon repart avec des dizaines d'idées, et une semaine chargée qui l'attend. Le risque : ne rien faire, parce que tout semble urgent. Les attaques automatisées, elles, n'attendent pas : une CVE critique est exploitée en quelques heures. Le plan doit dire **quoi faire d'abord**, **qui** le fait, et **comment on saura que c'est fait**.

```text
   MESURER ───────► CORRIGER ───────► REMESURER ───────► PLANIFIER ───────► AUDITER chaque mois
   kube-bench        écart CIS,        même commande,      vagues J+7,         la même mesure,
   trivy k8s         quick wins        même rapport        J+30, J+90          une date, une personne
   etat-securite
```

---

## Étape 0 : Préparer (5 min)

Le scan des images déployées prend plusieurs minutes : il démarre en arrière-plan.

**Terminal `lab`**

```bash
kubectl apply -f ~/formation/ateliers/commun/campus-depart.yaml
mkdir -p ~/atelier13 ~/livrables && cd ~/atelier13
cp ~/formation/ateliers/13-Audits-Plan-Durcissement/scripts/etat-securite.sh .
cp --update=none ~/formation/ateliers/13-Audits-Plan-Durcissement/starter/PLAN-DURCISSEMENT.md ~/livrables/
[ -f ~/livrables/RISQUES.md ] || cp ~/formation/ateliers/13-Audits-Plan-Durcissement/starter/RISQUES-exemple.md ~/livrables/RISQUES.md
# kube-bench, version épinglée (binaire et règles CIS)
curl -fsSL -o kube-bench.tgz https://github.com/aquasecurity/kube-bench/releases/download/v0.17.0/kube-bench_0.17.0_linux_amd64.tar.gz
mkdir -p kube-bench && tar -xzf kube-bench.tgz -C kube-bench
kubectl wait --for=condition=Available deployment --all -n campus --timeout=300s
# Scan des images déployées dans campus, en arrière-plan
nohup trivy k8s --include-namespaces campus --disable-node-collector --scanners vuln --severity HIGH,CRITICAL --report summary --timeout 20m > trivy-campus.txt 2> trivy.log &
```

---

## Exercice 1 : Mesurer l'état de départ (30 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Une mesure n'a de valeur que si on peut la **rejouer à l'identique** : même outil, même version, même commande.
* Le CIS Benchmark existe **pour k3s** : kube-bench le connaît.

</div>

**À faire :** lisez le script d'état avant de le lancer (il est en lecture seule), puis lancez-le.

**Terminal `lab`**

```bash
# Que fait ce script ? Seulement des « kubectl get » : vérifiez-le
grep -n "kubectl" etat-securite.sh | head -15
bash etat-securite.sh | tee etat-avant.txt
```

**À faire :** mesurez l'écart au benchmark CIS de k3s.

**Terminal `lab`**

```bash
cd ~/atelier13/kube-bench
sudo ./kube-bench run --targets master,node,policies --benchmark k3s-cis-1.11 --config-dir ./cfg --config ./cfg/config.yaml > ../cis-avant.txt
grep -A5 "== Summary total" ../cis-avant.txt
grep "^\[FAIL\]" ../cis-avant.txt
# La remédiation proposée pour 1.2.30
grep -A6 "^1.2.30" ../cis-avant.txt
cd ~/atelier13
```

Deux `FAIL` attendus : `1.2.30`, que vous corrigerez, et `1.2.26` (`--etcd-cafile`), sans objet ici : la base de ce k3s est SQLite, pas etcd. Sur un k3s à plusieurs serveurs avec etcd embarqué, il faut le vérifier.

**À faire :** situez votre version de k3s, puis lisez le scan des images (relancez la commande s'il n'est pas fini).

**Terminal `lab`**

```bash
# Version installée, puis dernière version publiée pour sa branche (1.37) et version stable
kubectl get nodes
curl -s https://update.k3s.io/v1-release/channels | jq -r '.data[] | select(.name == "v1.37" or .name == "stable") | "\(.name) : \(.latest)"'
# Le scan des images : terminé quand « jobs » n'affiche plus rien
jobs; cat trivy-campus.txt
```

**À faire :** reportez ces mesures dans la partie 1 du plan (`micro ~/livrables/PLAN-DURCISSEMENT.md`), colonne « Lab, départ ».

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Votre version de k3s est-elle la dernière de sa branche ? Combien de versions mineures de retard sur `stable` ? Que faudra-t-il surveiller dans six mois ?
2. Les images du Campus étaient « propres » le jour de leur construction. Pourquoi ne le sont-elles plus ?

</div>

---

## Exercice 2 : Corriger, puis remesurer (30 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Les meilleures corrections sont souvent **petites** : un argument, un label, un type de Service.
* On sauvegarde **avant** de toucher à la configuration du cluster.

</div>

**À faire :** sauvegardez la base de k3s et ses clés, et vérifiez la copie.

**Terminal `lab`**

```bash
# Dossier lisible par root seul : la sauvegarde contient TOUS les Secrets
sudo install -d -m 700 /root/sauvegarde-k3s
sudo sqlite3 /var/lib/rancher/k3s/server/db/state.db ".backup '/root/sauvegarde-k3s/state.db'"
sudo cp -a /var/lib/rancher/k3s/server/token /var/lib/rancher/k3s/server/cred /var/lib/rancher/k3s/server/tls /etc/rancher/k3s /root/sauvegarde-k3s/
sudo sqlite3 /root/sauvegarde-k3s/state.db 'PRAGMA integrity_check;'
```

Résultat attendu : `ok`. Une sauvegarde qui n'a jamais été relue n'est pas une sauvegarde.

**À faire :** corrigez l'écart CIS `1.2.30` dans un fichier à part, puis redémarrez k3s.

**Terminal `lab`**

```bash
sudo mkdir -p /etc/rancher/k3s/config.yaml.d
sudo tee /etc/rancher/k3s/config.yaml.d/30-cis.yaml > /dev/null <<'EOF'
# Écarts CIS corrigés (kube-bench, profil k3s-cis-1.11)
kube-apiserver-arg+:
  - "service-account-extend-token-expiration=false"    # CIS 1.2.30
kube-controller-manager-arg+:
  - "terminated-pod-gc-threshold=10"                   # CIS 1.3.1
EOF
sudo systemctl restart k3s
until kubectl get nodes >/dev/null 2>&1; do sleep 3; done; kubectl get nodes
```

Le `+` **ajoute** ces arguments à ceux des autres fichiers : l'audit de l'Atelier 10 et le chiffrement de l'Atelier 06 sont conservés.

**À faire :** appliquez trois quick wins au Campus. Après chacun, le site doit toujours répondre.

| Quick win | Ce qu'il ferme |
| :--- | :--- |
| **A.** Services `campus-postgres` et `campus-frontend` en `ClusterIP` | la base publiée sur un port de la machine |
| **B.** Label Pod Security : `enforce=baseline`, `warn=restricted` | les pods privilégiés |
| **C.** Plus de jeton de compte de service monté | le vol de jeton depuis un pod |

**Terminal `lab`**

```bash
# A. Fermer les NodePorts
for s in campus-postgres campus-frontend; do
  kubectl patch service "$s" -n campus --type=json \
    -p '[{"op":"replace","path":"/spec/type","value":"ClusterIP"},{"op":"remove","path":"/spec/ports/0/nodePort"}]'
done
curl -s -o /dev/null -w 'Campus : HTTP %{http_code}\n' http://localhost/
# B. Refuser ce que baseline interdit, avertir pour restricted
kubectl label namespace campus pod-security.kubernetes.io/enforce=baseline pod-security.kubernetes.io/warn=restricted --overwrite
# C. Plus de jeton automatique, puis recréer les pods : la base d'abord (le backend y recrée ses tables)
kubectl patch serviceaccount default -n campus -p '{"automountServiceAccountToken": false}'
kubectl rollout restart deployment/campus-postgres -n campus && kubectl rollout status deployment/campus-postgres -n campus
kubectl rollout restart deployment/campus-backend deployment/campus-frontend -n campus
kubectl rollout status deployment/campus-backend -n campus --timeout=180s
kubectl rollout status deployment/campus-frontend -n campus --timeout=120s
curl -s -o /dev/null -w 'Campus : HTTP %{http_code}\n' http://localhost/
```

**À faire :** prouvez les corrections, puis remesurez avec **exactement** les mêmes commandes.

**Terminal `lab`**

```bash
# A, B, C : trois refus attendus
timeout 3 bash -c '</dev/tcp/127.0.0.1/30432' 2>/dev/null && echo "30432 OUVERT" || echo "30432 FERMÉ"
kubectl run essai -n campus --image=busybox:1.36 --privileged --dry-run=server
kubectl exec -n campus deploy/campus-backend -- ls /var/run/secrets/kubernetes.io/serviceaccount
# Remesure : CIS et indicateurs
cd kube-bench && sudo ./kube-bench run --targets master,node,policies --benchmark k3s-cis-1.11 --config-dir ./cfg --config ./cfg/config.yaml > ../cis-apres.txt && cd ..
diff <(grep '^\[' cis-avant.txt) <(grep '^\[' cis-apres.txt)
bash etat-securite.sh | tee etat-apres.txt | tail -15
```

<details class="example" markdown>
<summary><strong>Résultat attendu (extrait)</strong></summary>

```text
30432 FERMÉ
Error from server (Forbidden): pods "essai" is forbidden: violates PodSecurity "baseline:latest": privileged …
ls: cannot access '/var/run/secrets/kubernetes.io/serviceaccount': No such file or directory
< [FAIL] 1.2.30 Ensure that the --service-account-extend-token-expiration parameter is set to false (Automated)
---
> [PASS] 1.2.30 Ensure that the --service-account-extend-token-expiration parameter is set to false (Automated)
```

Trois refus, trois succès. Le score de `etat-securite.sh` monte.

</details>

**À faire :** reportez les mesures d'arrivée dans la partie 1 du plan.

---

## Exercice 3 : Écrire votre plan (50 min)

<div class="admonition abstract" markdown>
<p class="admonition-title"><strong>Ce que vous allez comprendre</strong></p>

* Prioriser, c'est surtout décider ce qu'on ne fait **pas** cette semaine.
* Une action sans responsable, sans échéance ou sans preuve n'est pas une action : c'est un souhait.

</div>

**À faire :** remplissez `~/livrables/PLAN-DURCISSEMENT.md`, pour **votre** environnement (k3s, Bitbucket, serveurs Docker), dans cet ordre.

| Partie | Temps | Ce qu'on attend |
| :--- | :---: | :--- |
| 2. Risques prioritaires | 10 min | 5 à 8 risques tirés de `RISQUES.md`, **vérifiés pour votre production** ; au moins un pour k3s, un pour Bitbucket, un pour Docker |
| 3. Vague 1 (J+7) | 15 min | 3 à 5 actions de moins d'une demi-journée, chacune avec **une** personne et **une commande de preuve** |
| 3. Vagues 2 et 3 (J+30, J+90) | 10 min | l'action, le responsable, la preuve |
| 3. Retour arrière, risques acceptés | 5 min | pour l'action la plus risquée ; au moins un risque accepté, daté |
| 4 et 5. Indicateurs, rituels | 5 min | les valeurs de `etat-securite.sh` ; la **date** du premier audit mensuel |
| 6. Ma vague 1 en cinq lignes | 5 min | ce que vous présenterez |

```text
              IMPACT fort
                  │
   VAGUE 1 (J+7)  │  VAGUE 2 ou 3 : à planifier,
   quick wins     │  à découper, à essayer sur le lab
 ─────────────────┼─────────────────────────  EFFORT fort
   quand on a     │
   cinq minutes   │  à ne pas faire
```

Pour ordonner les vagues :

* ce qui **ferme une exposition** passe avant ce qui durcit l'intérieur ;
* ce qui **observe** (`warn`, `audit`, `dryrun`) passe avant ce qui **bloque** ;
* ce qui permet de **revenir en arrière** (sauvegarde testée) passe avant ce qui peut casser ;
* une **montée de version** (k3s, images) se planifie : branche suivie, essai sur le lab, fenêtre de maintenance.

| Module | Où trouver vos idées d'actions |
| :--- | :--- |
| 1. Risques | `RISQUES.md` |
| 2. Images et registres | Ateliers 04 et 05, `POLITIQUE-ANALYSE-IMAGES.md` |
| 3. Cluster | Ateliers 06 à 08, `MODELE-RBAC-NETPOL.md` |
| 4. Pipeline et supervision | Ateliers 09 à 12, `CHAINE-CONTROLE.md` |
| 5. Amélioration continue | cet atelier : mesures, sauvegarde, mises à jour, audits planifiés |

<details class="tip" markdown>
<summary><strong>Indice : tout me semble urgent</strong></summary>

Pour chaque action candidate à la vague 1, trois questions. Un seul « non » : elle passe en vague 2.

1. Est-ce terminé en moins d'une demi-journée, essais compris ?
2. Est-ce que je sais l'annuler en moins de dix minutes ?
3. Est-ce que cela ferme un risque P1, **ou** me donne une information qui me manque ?

</details>

<div class="admonition question" markdown>
<p class="admonition-title"><strong>À vous de répondre</strong></p>

1. Si une seule action de la vague 1 devait aboutir, laquelle ? Pourquoi celle-là ?
2. Quel est aujourd'hui votre délai entre la publication d'un correctif critique et sa mise en production ? Quel délai visez-vous ?

</div>

---

## Restitution (45 min, tous ensemble)

Chaque stagiaire présente sa **vague 1** en 4 minutes (partie 6 du plan), puis le groupe pose une question. Ensuite, emportez vos livrables.

**PC (PowerShell)**

```powershell
# Copie tous vos livrables de lab dans le dossier courant du PC
scp -r lab:~/livrables .
```

> Ces documents décrivent vos faiblesses : ne les rangez pas dans un dépôt public.

---

## À retenir

* On **mesure** avant de corriger, et on **remesure** avec la même commande : une amélioration se prouve.
* Les quick wins (fermer une exposition, un label, un réglage) ferment beaucoup de risque pour peu d'effort.
* Une image propre **vieillit** ; une version de k3s aussi : la veille, la sauvegarde testée et la mise à jour planifiée font partie de la sécurité.
* Un plan tient en **vagues** courtes, avec une personne, une preuve et une date par action, et un **audit mensuel** qui a lieu.

---

## Critères de Validation (Checklist)

- [ ] `cis-avant.txt` et `cis-apres.txt` existent, et `1.2.30` est passé de `FAIL` à `PASS`.
- [ ] La sauvegarde de k3s répond `ok` à `PRAGMA integrity_check`.
- [ ] Les trois quick wins sont prouvés par trois refus, et le Campus répond.
- [ ] **Livrable :** `~/livrables/PLAN-DURCISSEMENT.md` a ses mesures, une vague 1 complète, ses indicateurs et la date du premier audit.

---

## Nettoyage

Les réglages de k3s (`30-cis.yaml`, audit, chiffrement) **restent** : ce sont les bons. La sauvegarde reste dans `/root/sauvegarde-k3s`.

**Terminal `lab`**

```bash
kubectl delete namespace campus
cd ~ && rm -rf ~/atelier13
```
