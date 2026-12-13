# Vue d'Ensemble des Travaux Pratiques

<div class="admonition note" markdown>
<p class="admonition-title"><strong>Un parcours enchaîné</strong></p>

Chaque atelier durcit un peu plus l'application fil rouge **Campus Summer Portal**, de l'image Docker jusqu'au plan de durcissement. Chaque module se termine par un **atelier fil rouge**, dont vous rédigez le livrable.

</div>

<div class="admonition tip" markdown>
<p class="admonition-title"><strong>Des ateliers indépendants</strong></p>

Chaque atelier commence par une **étape 0** qui remet en place ce dont il a besoin sur votre machine `lab` : vous pouvez reprendre un atelier sans avoir terminé les autres.

</div>

---

## Comment utiliser les encadrés ?

* Les encadrés rouges **« À vous de répondre »** contiennent les questions, reprises en fin d'atelier.
* Les encadrés **« Indice »** sont repliés : ouvrez-les seulement si vous bloquez.
* Les encadrés **« Résultat attendu »** montrent ce que votre terminal doit afficher : ouvrez-les après avoir lancé les commandes.

---

## Jour 1

| Atelier | Titre | Notions clés |
| :---: | :--- | :--- |
| **[00](00-environnement-k3s.md)** | **Préparer l'environnement** | AWS CloudShell, machine `lab`, k3s par défaut, `ssh lab`, tunnel SSH, arrêt le soir |
| **[01](01-rappels-docker.md)** | **Rappels Docker** | Conteneurs, ports publiés, couches de l’image, volumes, limite de mémoire |
| **[02](02-rappels-kubernetes-k3s.md)** | **Rappels Kubernetes sur k3s** | Pod et erreur d’image, Deployments et retour arrière, Service et DNS, NodePort |
| **[03](03-analyser-risques-architecture.md)** | **Fil rouge : analyser les risques d'une architecture** | Risques prouvés par une commande, CIS, matrice probabilité × impact, `RISQUES.md` |
| **[04](04-durcir-image-execution-docker.md)** | **Durcir le Dockerfile et l'exécution Docker** | Secret dans une couche, Dockerfile durci (démo puis backend du Campus) : image minimale, multi-stage, non-root ; puis `--read-only`, capabilities |
| [04bis](04bis-durcir-image-execution-docker.md) | Même atelier, **version mission** : enquête, tests d'acceptation, prédictions | Vous trouvez vous-même les commandes clés |
| **[05](05-registre-prive-politique-analyse.md)** | **Fil rouge : valider l'image et la déployer** | Registre authentifié, Trivy `--exit-code 1`, `.trivyignore` daté, SBOM, premier pipeline Bitbucket, déploiement dans k3s |
| [05bis](05bis-registre-prive-politique-analyse.md) | Même atelier, **version mission** : missions avec tests, attaque du registre, prédictions | Vous trouvez vous-même les commandes clés |

## Jour 2

| Atelier | Titre | Notions clés |
| :---: | :--- | :--- |
| **[06](06-acces-cluster-api-rbac-secrets.md)** | **Accès au cluster, RBAC et Secrets** | Port 6443 et `401`, jeton de ServiceAccount, binding cluster-admin, `auth can-i`, chiffrement des Secrets |
| [06bis](06bis-acces-cluster-api-rbac-secrets.md) | Même atelier, **version mission** : enquêtes de l'auditeur, correction validée par des tests, droits prouvés | Vous trouvez vous-même les commandes clés |
| **[07](07-pod-security-networkpolicies.md)** | **Pods durcis et NetworkPolicies** | Pod privilégié, Pod Security Admission, `securityContext`, default-deny, règles par labels |
| [07bis](07bis-pod-security-networkpolicies.md) | Même atelier, **version mission** : enquête sur le pod d'évasion, prédictions, cloisonnement validé par des tests | Vous trouvez vous-même les commandes clés |
| **[08](08-modele-rbac-netpol-gatekeeper.md)** | **Fil rouge : modèle RBAC et NetworkPolicies, Gatekeeper** | Recette et production, script de vérification, pas de `latest`, limites obligatoires |
| [08bis](08bis-modele-rbac-netpol-gatekeeper.md) | Même atelier, **version mission** : interdictions prouvées par le stagiaire, prédictions sur Gatekeeper | Vous trouvez vous-même les commandes clés |
| **[09](09-analyse-statique-manifests-helm-terraform.md)** | **Analyse statique** | `helm template`, Trivy config, Checkov, Kubesec, Terraform, SonarQube |
| [09bis](09bis-analyse-statique-manifests-helm-terraform.md) | Même atelier, **version mission** : prédictions sur les scanners, notes et secret trouvés par le stagiaire | Vous trouvez vous-même les commandes clés |
| **[10](10-journaux-audit-loki.md)** | **Journal d'audit et Loki** | Politique d'audit, niveaux Metadata / Request, qui a créé le binding, LogQL |
| [10bis](10bis-journaux-audit-loki.md) | Même atelier, **version mission** : enquête dans le journal d'audit, prédictions sur les traces | Vous trouvez vous-même les commandes clés |

## Jour 3

| Atelier | Titre | Notions clés |
| :---: | :--- | :--- |
| **[11](11-supervision-prometheus-grafana.md)** | **Prometheus, Grafana et alertes** | PodMonitor, métriques HTTP, règle d'alerte (fenêtre, seuil, durée), tableau Grafana |
| [11bis](11bis-supervision-prometheus-grafana.md) | Même atelier, **version mission** : attaques mesurées en PromQL par le stagiaire, prédictions sur les alertes | Vous trouvez vous-même les commandes clés |
| **[12](12-detection-falco-alertes.md)** | **Falco et alertes** | eBPF, règles Falco, règle propre au Campus, Falcosidekick, routage des alertes critiques |
| [12bis](12bis-detection-falco-alertes.md) | Même atelier, **version mission** : intrusion jouée par le stagiaire, prédictions des alertes, routage validé par des tests | Vous trouvez vous-même les commandes clés |
| **[13](13-chaine-controle-bitbucket-pipelines.md)** | **Fil rouge : chaîne de contrôle Bitbucket Pipelines** | gitleaks, hadolint, Trivy, runner auto-hébergé, restriction de `main`, déploiement par digest |
| [13bis](13bis-chaine-controle-bitbucket-pipelines.md) | Même atelier, **version mission** : prédictions sur la chaîne, signature vérifiée et image pirate poussée par le stagiaire | Vous trouvez vous-même les commandes clés |
| **[14](14-audits-plan-durcissement.md)** | **Fil rouge final : plan de durcissement** | kube-bench (profil k3s), trivy k8s, quick wins, mesure avant / après, J+7 / J+30 / J+90 |
| [14bis](14bis-audits-plan-durcissement.md) | Même atelier, **version mission** : script d'audit vérifié, quick wins prouvés par le stagiaire, prédictions | Vous trouvez vous-même les commandes clés |

---


## Prérequis techniques

Un navigateur et votre accès AWS Academy Learner Lab suffisent ; PowerShell sur votre PC sert pour les tunnels SSH. Commencez par l'[Atelier 00](00-environnement-k3s.md).
