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
| **[04](04-durcir-image-execution-docker.md)** | **Durcir le Dockerfile et l'exécution Docker** | Retrouver les secrets d'une image, puis la durcir : image minimale, multi-stage, non-root, `.dockerignore` ; enfin la lancer verrouillée : `--read-only`, capabilities |
| **[05](05-registre-prive-politique-analyse.md)** | **Fil rouge : valider l'image et la déployer** | Registre authentifié, Trivy `--exit-code 1`, `.trivyignore` daté, SBOM, premier pipeline Bitbucket, déploiement dans k3s |

## Jour 2

| Atelier | Titre | Notions clés |
| :---: | :--- | :--- |
| **[06](06-acces-cluster-api-rbac-secrets.md)** | **Accès au cluster, RBAC et Secrets** | Rappel RBAC (`auth can-i`), port 6443 et `401`, jeton de ServiceAccount, binding cluster-admin, chiffrement des Secrets |
| **[07](07-pod-security-networkpolicies.md)** | **Pods durcis et NetworkPolicies** | Pod privilégié, Pod Security Admission, `securityContext`, default-deny, règles par labels |
| **[08](08-modele-rbac-netpol-gatekeeper.md)** | **Fil rouge : RBAC, réseau et Gatekeeper** | Recette et production, script de vérification, pas de `latest`, pas de NodePort en production |
| **[09](09-analyse-statique-manifests-helm-terraform.md)** | **Analyse statique** | `helm template`, Trivy config, Checkov, Kubesec, Terraform, SonarQube |
| **[10](10-journaux-audit-loki.md)** | **Journal d'audit et Loki** | Politique d'audit, niveaux Metadata / Request, qui a créé le binding, LogQL |

## Jour 3

| Atelier | Titre | Notions clés |
| :---: | :--- | :--- |
| **[11](11-supervision-prometheus-grafana.md)** | **Prometheus, Grafana et alertes** | Métriques de l'API du Campus, balayage de l'API, essais de jetons, PodMonitor, PrometheusRule, tableau de bord |
| **[12](12-detection-falco-alertes.md)** | **Falco et alertes** | Appels système, shell dans un conteneur, `/etc/shadow`, pod privilégié, règle propre au Campus, alertes routées |
| **[13](13-chaine-controle-bitbucket-pipelines.md)** | **Fil rouge : la chaîne DevSecOps dans Bitbucket** | Runner auto-hébergé, secrets, Dockerfiles, configurations, image, Quality Gate SonarQube, Cosign, déploiement, pipeline empoisonné |
| **[14](14-audits-plan-durcissement.md)** | **Fil rouge final : audits et plan de durcissement** | kube-bench (CIS k3s), `trivy k8s`, sauvegarde de k3s, quick wins, remesure, plan par vagues J+7, J+30, J+90 |

---


## Prérequis techniques

Un navigateur et votre accès AWS Academy Learner Lab suffisent ; PowerShell sur votre PC sert pour les tunnels SSH. Commencez par l'[Atelier 00](00-environnement-k3s.md).
