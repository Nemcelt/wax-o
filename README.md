# Waxo & Magneta

Deux planètes de départ jumelles pour Factorio 2.1 + Space Age et Duo Stars, à jouer à deux. **Waxo**, la planète de la bougie : on y coule ses premières bougies, on cultive, on élève des abeilles. **Magneta**, la planète du courant : aurore permanente, lacs de ferrofluide, aimants et bobinages. Waxo ne fabrique aucune électricité, Magneta n'a ni combustible ni cire : chaque joueur commence sur l'une, et les deux échangent pièces et courant par le Relais du duo jusqu'au départ commun vers Nauvis.

*Two twin starting planets for Duo Stars (required), played together. Internal names keep the `wax-o-` prefix and the mod name `wax-o`. See CLAUDE.md, docs/MAGNETA.md and ..\duo-stars\docs\ADDONS.md.*

Cahiers des charges : Waxo, Waxo & Magneta ; conception de Magneta : `docs/MAGNETA.md`.

**Version 0.4.0** (voir `changelog.txt`), demande Duo Stars 0.10.0. Pour installer et lancer une partie à deux : [docs/JOUER-A-DEUX.md](docs/JOUER-A-DEUX.md).

## État : jalon 1, squelette jouable

| Domaine | Contenu |
| --- | --- |
| Départ | La partie commence sur Waxo, pas sur Nauvis (pas d'épave ni d'intro). |
| Planète | Entre Nauvis et Fulgora. Sols de cire marbrée, de cire coulée et de roche cireuse, lacs. Fer, cuivre, pierre, ozokérite ; ni charbon ni pétrole. Joncs sur les rives. |
| Avec Duo Stars | Étain, plomb et quartz sur Waxo, nécessaires aux recettes de Duo Stars. |
| Ozokérite | Cire minérale fossile : se mine, brûle (3 MJ), se fond. |
| Joncs | Se récoltent à la main ; donnent les mèches de jonc et remplacent le bois des petits poteaux. |
| Fondoir | 3×3, à combustible. Ozokérite → ozokérite fondue à 75 °C. |
| Ligne de coulée | 3×3, à combustible. Ozokérite fondue (60 à 85 °C) + mèche → bougie d'ozokérite. |

Les deux machines ont leur flamme qui s'allume et éclaire la nuit quand elles travaillent.

## Structure

| Dossier | Rôle |
| --- | --- |
| `data.lua`, `prototypes/` | Prototypes ; `prototypes/sprites.lua` est généré |
| `control.lua` | Départ sur Waxo |
| `graphics/` | Généré par `tools/make_graphics.py` |
| `locale/fr`, `locale/en` | Textes |
| `tools/` | Rendus, tests ; non publiés |

## Outils

Fermer Factorio avant les tests.

| Commande | Rôle |
| --- | --- |
| `python tools\make_graphics.py [--skip-render] [--only buildings rushes icons planet]` | Rend les modèles 3D avec Blender 5.2 (`tools/render.py`), puis écrit `graphics/` et `prototypes/sprites.lua` : sprites découpés (couleur, ombre, lueur), icônes, planète, sols sans raccord, minerai. Demande `pip install pillow numpy` |
| `powershell -ExecutionPolicy Bypass -File tools\test-load.ps1 [-WithDuo]` | Charge le mod dans un Factorio isolé, vérifie les images, génère une carte, vérifie la planète et fait couler une bougie par un fondoir et une ligne de coulée |
| `powershell -ExecutionPolicy Bypass -File tools\screenshots.ps1` | Après le test : ouvre la carte de test avec les graphismes et prend des captures (jour, nuit, vue large) dans `tools\build\screenshots\` |
| `blender --background --factory-startup --python tools\concept.py -- scene --night` | Rendus d'ambiance (prototype visuel) |
| `powershell -ExecutionPolicy Bypass -File tools\package.ps1` | Fabrique `dist\wax-o_<version>.zip` (seulement ce que le jeu lit) et vérifie que chaque fichier du dernier dump de `test-load.ps1` y est |

## Jouer avec la version en développement

```powershell
New-Item -ItemType Junction -Path "$env:APPDATA\Factorio\mods\wax-o" -Target "$env:USERPROFILE\Documents\Projets\wax-o"
```

Puis activer « Waxo » dans le menu Mods et lancer une nouvelle partie.
