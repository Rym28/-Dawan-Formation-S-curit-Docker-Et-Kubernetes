# Sécuriser Docker et Kubernetes — ateliers stagiaires

> **Programme officiel :** [Dawan, réf. CYB102776-F](https://www.dawan.fr/formations/cybersecurite/cybersecurite-avance-cloud-devsecops/securiser-docker-et-kubernetes) (3 jours de 7 h)
> **Fil rouge :** le *Campus Summer Portal* de l'Université Horizon (Nginx, Spring Boot, PostgreSQL), déployé sur **k3s** et livré par **Bitbucket Pipelines**

---

## Démarrer

1. Faites l'[Atelier 00](ateliers/00-Environnement-k3s/README.md) : il crée, depuis AWS CloudShell, votre propre machine de lab et son cluster k3s.
2. Enchaînez les ateliers dans l'ordre indiqué par le formateur. Chacun est **autonome** : son étape 0 remet en place ce dont il a besoin.

> **Attention :** les ateliers contiennent des démonstrations d'attaque. Lancez-les **uniquement sur votre machine de lab**, jamais sur un autre système.

## Ateliers

Toutes les commandes sont données : vous lisez, lancez, observez, et répondez aux questions. Les livrables des ateliers fil rouge sont à rédiger.

| # | Atelier | Module Dawan | Durée |
| :---: | :--- | :---: | :---: |
| 00 | [Créer sa machine de lab depuis CloudShell](ateliers/00-Environnement-k3s/README.md) | — | 20 min |
| 01 | [Rappels Docker par la pratique](ateliers/01-Rappels-Docker/README.md) | Rappels | 50 min |
| 02 | [Rappels Kubernetes par la pratique sur k3s](ateliers/02-Rappels-Kubernetes-k3s/README.md) | Rappels | 50 min |
| 03 | [**Fil rouge** : analyser une architecture conteneurisée et lister ses risques](ateliers/03-Analyser-Risques-Architecture/README.md) | 1 | 45 min |
| 04 | [Durcir le Dockerfile et l'exécution Docker](ateliers/04-Durcir-Image-Execution-Docker/README.md) | 2 | 85 min |
| 05 | [**Fil rouge** : valider l'image et la déployer : registre privé, analyse, pipeline, politique](ateliers/05-Registre-Prive-Politique-Analyse/README.md) | 2 | 60 min |
| 06 | [Accès au cluster : API server, RBAC, comptes de service, Secrets](ateliers/06-Acces-Cluster-API-RBAC-Secrets/README.md) | 3 | 70 min |
| 07 | [Pods durcis et NetworkPolicies](ateliers/07-Pod-Security-NetworkPolicies/README.md) | 3 | 80 min |
| 08 | [**Fil rouge** : modèle RBAC et NetworkPolicies d'entreprise, imposé par Gatekeeper](ateliers/08-Modele-RBAC-NetPol-Gatekeeper/README.md) | 3 | 70 min |
| 09 | [Analyse statique : manifests, chart Helm, Terraform](ateliers/09-Analyse-Statique-Manifests-Helm-Terraform/README.md) | 4 | 70 min |
| 10 | [Journaux de sécurité : audit de l'API server et Loki](ateliers/10-Journaux-Audit-Loki/README.md) | 4 | 45 min |
| 11 | [Supervision de sécurité : Prometheus, Grafana et alertes](ateliers/11-Supervision-Prometheus-Grafana/README.md) | 4 | 60 min |
| 12 | [Détection d'intrusion : Falco et alertes](ateliers/12-Detection-Falco-Alertes/README.md) | 4 | 60 min |
| 13 | [**Fil rouge** : chaîne de contrôle avec Bitbucket Pipelines](ateliers/13-Chaine-Controle-Bitbucket-Pipelines/README.md) | 4 | 90 min |
| 14 | [**Fil rouge final** : audits et plan de durcissement par étapes](ateliers/14-Audits-Plan-Durcissement/README.md) | 5 | 90 min |

Les dossiers `Lab-01` à `Lab-06` (module 4) sont repris dans les ateliers 09 à 13 (le `Lab-04` dans l'atelier 11).

## Contenu du dépôt

| Chemin | Contenu |
| :--- | :--- |
| `ateliers/` | Les 15 ateliers (énoncé `README.md`, fichiers de départ `starter/`, `manifests/`, `scripts/`) et `commun/campus-depart.yaml`, le déploiement **volontairement non sécurisé** du fil rouge |
| `campus-app/` | Sources de l'application fil rouge : backend, frontend, chart Helm. Ses mots de passe sont des valeurs de démonstration. |
| `Lab-01` à `Lab-06` | Labs du module 4 |
| `docs/`, `mkdocs.yml` | Site web des ateliers (MkDocs). `docs/ateliers/` et `docs/labs/` sont des copies, régénérées par `python scripts/synchroniser_docs.py` |
