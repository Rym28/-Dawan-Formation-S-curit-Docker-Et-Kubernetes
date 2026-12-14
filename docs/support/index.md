# Support de cours

Le support de la **partie cours** des jours 1 et 2, en lecture seule. Jour 1 : les rappels, le module 1 (les risques) et le module 2 (images, registre, analyse). Jour 2 : le module 3 (le cluster) et le début du module 4 (analyse statique, journaux). Chaque partie se termine par la slide de son atelier.

---

## Support de présentation

Le support (144 diapositives : 1 à 102 pour le jour 1, 103 à 144 pour le jour 2) se consulte ci-dessous. Naviguez avec les boutons ou les flèches du clavier (cliquez d'abord sur la visionneuse).

<div id="slide-viewer" class="slide-viewer" tabindex="0" data-total="144" data-base="slides/">
  <div class="sv-stage"><img class="sv-img" src="slides/slide-001.webp" alt="Diapositive 1" draggable="false"></div>
  <div class="sv-bar">
    <button type="button" class="sv-first md-button" title="Première diapositive">⏮</button>
    <button type="button" class="sv-prev md-button" title="Précédente">◀</button>
    <span class="sv-count"><input class="sv-input" type="number" min="1" value="1" aria-label="Numéro de diapositive"> / <span class="sv-total">144</span></span>
    <button type="button" class="sv-next md-button" title="Suivante">▶</button>
    <button type="button" class="sv-full md-button" title="Plein écran">⛶</button>
  </div>
</div>

---

## Plan du jour 1

| Partie | Diapositives | Mise en pratique |
| :--- | :---: | :--- |
| **Présentation de la formation** et fil rouge | 1 à 6 | [Atelier 00](../ateliers/00-environnement-k3s.md) |
| **Rappels Docker** | 7 à 23 | [Atelier 01](../ateliers/01-rappels-docker.md) |
| **Rappels Kubernetes**, vocabulaire de la sécurité, quiz | 24 à 53 | [Atelier 02](../ateliers/02-rappels-kubernetes-k3s.md) |
| **Introduction** : contexte, menaces, défense en profondeur | 54 à 64 | Activité « Build, Ship ou Run » |
| **Module 1** : comprendre les risques des conteneurs | 65 à 75 | [Atelier 03](../ateliers/03-analyser-risques-architecture.md) |
| **Module 2, partie 1** : durcir une image et son exécution | 76 à 85 | [Atelier 04](../ateliers/04-durcir-image-execution-docker.md) |
| **Module 2, partie 2** : registre, inventaire, barrière, pipeline | 86 à 102 | [Atelier 05](../ateliers/05-registre-prive-politique-analyse.md) |

## Plan du jour 2

| Partie | Diapositives | Mise en pratique |
| :--- | :---: | :--- |
| **Module 3, partie 1** : API server, RBAC, comptes de service, Secrets | 103 à 113 | [Atelier 06](../ateliers/06-acces-cluster-api-rbac-secrets.md) |
| **Module 3, partie 2** : isoler les pods et le réseau | 114 à 121 | [Atelier 07](../ateliers/07-pod-security-networkpolicies.md) |
| **Module 3, partie 3** : imposer les règles à l'entrée du cluster (Gatekeeper) | 122 à 129 | [Atelier 08](../ateliers/08-modele-rbac-netpol-gatekeeper.md) |
| **Module 4, partie 1** : Helm, Terraform, analyse statique | 130 à 140 | [Atelier 09](../ateliers/09-analyse-statique-manifests-helm-terraform.md) |
| **Module 4, partie 2** : centraliser les journaux, journal d'audit | 141 à 144 | [Atelier 10](../ateliers/10-journaux-audit-loki.md) |
