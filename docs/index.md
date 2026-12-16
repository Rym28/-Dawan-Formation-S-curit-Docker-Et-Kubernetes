# Sécuriser Docker et Kubernetes

Bienvenue sur le portail des ateliers pratiques de la formation Dawan **Sécuriser Docker et Kubernetes** (réf. [CYB102776-F](https://www.dawan.fr/formations/cybersecurite/cybersecurite-avance-cloud-devsecops/securiser-docker-et-kubernetes), 3 jours).
Un **projet fil rouge**, le **Campus Summer Portal**, est durci pas à pas, de l'image Docker à la supervision du cluster, sur **k3s** et avec **Bitbucket Pipelines**.

---

## Le fil rouge : Campus Summer Portal

L'Université Horizon publie ses offres de stages d'été avec le Campus Summer Portal. L'équipe l'a déployé sur un k3s **avec ses réglages par défaut** : tout fonctionne, rien n'a été pensé pour la sécurité.

```text
frontend (Nginx) ──/api──> backend (Spring Boot) ──> PostgreSQL
```

Chaque atelier commence par **montrer la faille**, puis la **détecte**, la **corrige** et **prouve** la correction par une seconde mesure.

---

## Le parcours

```mermaid
flowchart LR
    R["00-02 · Environnement et rappels"] --> M1["03 · Risques"]
    M1 --> M2["04-05 · Images et registre"]
    M2 --> M3["06-08 · Cluster"]
    M3 --> M4["09-13 · Pipelines et supervision"]
    M4 --> M5["14 · Plan de durcissement"]
```

Les ateliers publiés pour l'instant vont de 00 à 14 (jours 1 à 3). Les corrigés (01 à 14) sont dans le menu **Corrigés** : faites d'abord l'atelier, puis vérifiez.

<div class="grid cards" markdown>

-   :material-cloud-outline: __Atelier 00 : Préparer l'environnement__

    ---

    Votre machine `lab` créée en une commande depuis AWS CloudShell : Docker, k3s et les outils.

    [:octicons-arrow-right-24: Accéder à l'Atelier 00](ateliers/00-environnement-k3s.md)

-   :material-docker: __Ateliers 01 et 02 : Rappels Docker et Kubernetes__

    ---

    Processus isolé, couches, socket Docker ; objets, kubectl et Helm sur k3s.

    [:octicons-arrow-right-24: Accéder à l'Atelier 01](ateliers/01-rappels-docker.md)

-   :material-magnify-scan: __Atelier 03 : Analyser les risques__

    ---

    **Fil rouge module 1** : huit risques prouvés par une commande, rattachés au CIS et priorisés.

    [:octicons-arrow-right-24: Accéder à l'Atelier 03](ateliers/03-analyser-risques-architecture.md)

-   :material-package-variant-closed: __Ateliers 04 et 05 : Images et registre__

    ---

    Dockerfile durci, puis image validée : registre privé authentifié, barrière Trivy, SBOM et déploiement (**fil rouge module 2**).

    [:octicons-arrow-right-24: Accéder à l'Atelier 04](ateliers/04-durcir-image-execution-docker.md)

-   :material-kubernetes: __Ateliers 06 à 08 : Le cluster__

    ---

    API server, RBAC, Secrets chiffrés, Pod Security, NetworkPolicies et Gatekeeper (**fil rouge module 3**).

    [:octicons-arrow-right-24: Accéder à l'Atelier 06](ateliers/06-acces-cluster-api-rbac-secrets.md)

-   :material-radar: __Ateliers 09 et 10 : Analyse et journaux__

    ---

    Analyse statique des manifests, du chart Helm et de Terraform ; journal d'audit de l'API server et Loki.

    [:octicons-arrow-right-24: Accéder à l'Atelier 09](ateliers/09-analyse-statique-manifests-helm-terraform.md)

-   :material-bell-alert-outline: __Ateliers 11 et 12 : Supervision et détection__

    ---

    Métriques et alertes Prometheus, tableau de bord Grafana ; détection d'intrusion avec Falco et alertes routées.

    [:octicons-arrow-right-24: Accéder à l'Atelier 11](ateliers/11-supervision-prometheus-grafana.md)

-   :material-source-branch-check: __Atelier 13 : La chaîne DevSecOps__

    ---

    **Fil rouge module 4** : runner auto-hébergé, contrôles bloquants, Quality Gate SonarQube, signature Cosign, déploiement, pipeline empoisonné.

    [:octicons-arrow-right-24: Accéder à l'Atelier 13](ateliers/13-chaine-controle-bitbucket-pipelines.md)

-   :material-clipboard-check-outline: __Atelier 14 : Audits et plan de durcissement__

    ---

    **Fil rouge final** : mesurer (kube-bench, `trivy k8s`, état de sécurité), sauvegarder, corriger, remesurer, puis écrire son plan par vagues.

    [:octicons-arrow-right-24: Accéder à l'Atelier 14](ateliers/14-audits-plan-durcissement.md)

</div>

---

## Démarrage rapide

Tout se passe dans le navigateur et sur votre machine de lab : commencez par l'[Atelier 00](ateliers/00-environnement-k3s.md).

> **Attention :** les ateliers contiennent des démonstrations d'attaque. Lancez-les **uniquement sur votre machine de lab**, jamais sur un autre système.
