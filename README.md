# Wax-O

La planète de la bougie : une planète de départ pour Factorio 2.1 + Space Age, entièrement tournée vers la fabrication de bougies. On y atterrit, on coule ses premières bougies, on cultive, on élève des abeilles, et on la quitte pour Nauvis quand la paraffine manque.

*A candle-making starting planet for Factorio 2.1 + Space Age, and the first planet add-on of Duo Stars (required). See CLAUDE.md and ..\duo-stars\docs\ADDONS.md.*

Cahier des charges : Wax-O – Cahier des charges.

## État : jalon 1, squelette jouable

| Domaine | Contenu |
| --- | --- |
| Départ | La partie commence sur Wax-O, pas sur Nauvis (pas d'épave ni d'intro). |
| Planète | Entre Nauvis et Fulgora. Sols de cire marbrée, de cire coulée et de roche cireuse, lacs. Fer, cuivre, pierre, ozokérite ; ni charbon ni pétrole. Joncs sur les rives. |
| Avec Duo Stars | Étain, plomb et quartz sur Wax-O, nécessaires aux recettes de Duo Stars. |
| Ozokérite | Cire minérale fossile : se mine, brûle (3 MJ), se fond. |
| Joncs | Se récoltent à la main ; donnent les mèches de jonc et remplacent le bois des petits poteaux. |
| Fondoir | 3×3, à combustible. Ozokérite → ozokérite fondue à 75 °C. |
| Ligne de coulée | 3×3, à combustible. Ozokérite fondue (60 à 85 °C) + mèche → bougie d'ozokérite. |

Les deux machines ont leur flamme qui s'allume et éclaire la nuit quand elles travaillent.

## Structure

| Dossier | Rôle |
| --- | --- |
| `data.lua`, `prototypes/` | Prototypes ; `prototypes/sprites.lua` est généré |
| `control.lua` | Départ sur Wax-O |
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

## Jouer avec la version en développement

```powershell
New-Item -ItemType Junction -Path "$env:APPDATA\Factorio\mods\wax-o" -Target "$env:USERPROFILE\Documents\Projets\wax-o"
```

Puis activer « Wax-O » dans le menu Mods et lancer une nouvelle partie.
