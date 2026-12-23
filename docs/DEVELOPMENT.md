# Waxo & Magneta : développement

La page d'accueil du dépôt ([README.md](../README.md)) présente le mod aux joueurs, en anglais. Ce fichier sert à travailler sur le mod. Conception des deux planètes : [MAGNETA.md](MAGNETA.md) ; architecture des extensions de Duo Stars : `..\duo-stars\docs\ADDONS.md` ; textes de la page du portail : [portal/description.md](portal/description.md).

Les noms internes gardent le préfixe `wax-o-` et le nom de mod `wax-o`, même si le joueur voit « Waxo & Magneta » : les sauvegardes et les tables de Duo Stars en dépendent.

## Structure

| Dossier | Rôle |
| --- | --- |
| `data.lua`, `data-updates.lua`, `data-final-fixes.lua`, `prototypes/` | Prototypes ; `prototypes/world.lua` est la déclaration à Duo Stars (`DuoStars.register_world`) ; `prototypes/sprites.lua` est généré |
| `settings.lua` | Réglages (mode solo) |
| `control.lua`, `scripts/` | Scripts en jeu : choix de la planète et Relais du duo (`twin.lua`), Magneta, ses ennemis et son réseau, abeilles, départ |
| `graphics/` | Généré par les outils de `tools/` |
| `locale/fr`, `locale/en` | Textes, le français d'abord |
| `docs/images/` | Rendus des bâtiments et paysages ; `docs/portal/` : page du portail et ses images |
| `tools/` | Rendus, tests, paquet ; non publiés |

## Outils

Fermer Factorio avant les tests.

| Commande | Rôle |
| --- | --- |
| `powershell -ExecutionPolicy Bypass -File tools\test-load.ps1 -WithDuo` | Test de référence : charge le mod avec Duo Stars dans un Factorio isolé, vérifie les images, génère une carte et lance le self-test (`tools/selftest`) |
| `powershell -ExecutionPolicy Bypass -File tools\screenshots.ps1` | Après le test : ouvre la carte de test avec les graphismes et prend des captures (Waxo de jour, de nuit, vue large, établi, murs ; Magneta) dans `tools\build\screenshots\` ; à lancer depuis un vrai terminal, la fenêtre du jeu doit s'ouvrir |
| `python tools\portal-images.py` | Compose les images du portail et du README dans `docs/portal/images/` à partir de ces captures et de `docs/images/` |
| `python tools\make_planets.py [--render]` | Images des planètes vues de l'espace (`graphics/planets/`, `docs/images/planet-pair.png`) ; ne pas relancer les anciennes étapes de planète de `make_graphics.py` ou `make_magneta_world.py`, elles les écraseraient |
| `python tools\make_graphics.py [--skip-render] [--only ...]` | Rend les modèles 3D avec Blender 5.2 (`tools/render.py`), puis écrit `graphics/` et `prototypes/sprites.lua` ; les autres `make_*.py` font de même par domaine (abeilles, logistique, Magneta...). Demande `pip install pillow numpy` |
| `python tools\make_shuttle.py [--skip-render]` | Images du départ : navettes, pas de tir, capsules, parachutes, flammes, fumée (écrit aussi `prototypes/sprites_shuttle.lua`) |
| `python tools\check_locale.py` | Traductions manquantes |
| `powershell -ExecutionPolicy Bypass -File tools\package.ps1` | Fabrique `dist\wax-o_<version>.zip` (seulement ce que le jeu lit) et vérifie que chaque fichier du dernier dump de `test-load.ps1` y est |

Les tests automatiques ne remplacent pas une vraie partie : le choix de la planète, le Relais et le jeu à deux demandent des joueurs. Guide d'une partie à deux en développement : [JOUER-A-DEUX.md](JOUER-A-DEUX.md).

## Jouer avec la version en développement

Duo Stars doit être installé aussi (lien vers son dépôt ou zips, voir son `docs/DEVELOPMENT.md`).

```powershell
New-Item -ItemType Junction -Path "$env:APPDATA\Factorio\mods\wax-o" -Target "$env:USERPROFILE\Documents\Projets\wax-o"
```

Puis activer « Waxo & Magneta » dans le menu Mods et lancer une nouvelle partie.

## Licence

MIT, voir [LICENSE](../LICENSE) ; graphismes dérivés de Factorio : voir [CREDITS.md](../CREDITS.md).
