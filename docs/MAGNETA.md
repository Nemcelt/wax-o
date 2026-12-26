# Magneta et Waxo : deux planètes jumelles

Décidé le 4 novembre 2026. Ce document fait référence pour Magneta et pour la refonte de Waxo qui la rend dépendante de Magneta. Il complète `tools/CONTRACT.md` (noms partagés) et `..\duo-stars\docs\ADDONS.md`.

## Le principe

- Un seul mod (le dépôt `wax-o`, nom interne `wax-o` pour l'instant), **deux planètes de départ** : Waxo (la cirière) et Magneta (le développeur).
- Au début de la partie, le premier joueur choisit sa planète ; le dernier à choisir part forcément sur l'autre. Le mod est fait pour au moins deux joueurs. **Mode solo** (réglage de la carte « Mode solo », modifiable en cours de partie) : le Relais devient un téléporteur ; on ouvre le Relais et on « traverse » vers celui de l'autre planète. On réapparaît sur la dernière planète traversée. La commande `/twin-switch` reste pour les administrateurs.
- **Un seul arbre de recherche** (même force).
- **Les deux planètes ne peuvent pas vivre l'une sans l'autre** : Waxo, c'est le feu et la flamme, elle ne produit **aucune électricité** ; Magneta, c'est le courant, elle n'a **ni combustible, ni matière organique, ni cire**. Chacune fabrique la moitié de ce dont l'autre a besoin. Pas tout : chaque planète garde une vraie économie à elle.
- **Personne n'est bloqué net** : pendant l'acte I, chaque objet importé a un **substitut local** 3 à 5 fois plus cher ou plus lent (mica au lieu du papier paraffiné, fours à combustible au lieu des machines électriques). Les seuls verrous durs sont les **jalons du duo** (voir plus bas) et le départ.
- Voyage : acte I séparés (chacun sur sa planète, reliés par le Relais) → acte II retrouvailles sur Nauvis (Duo Stars classique jusqu'à Lumen) → acte III retour, chacun chez soi ou chez l'autre (facultatif).

## Le Relais du duo (un sur chaque planète)

- Bâtiment **5×5**, posé par le script près du point d'atterrissage de chaque planète au début de la partie. **Ni démontable, ni déplaçable, ni destructible, ni copiable dans un plan.**
- Un seul inventaire partagé entre les deux Relais (type `linked-container`, même `link_id`) : ce que l'un met, l'autre le prend. Filtres et barre par case (`inventory_type = "with_filters_and_bar"`), donc on réserve des cases ; le sens se règle avec les **filtres des bras** de chaque côté. Les bras peuvent le remplir et le vider : on automatise.
- Le Relais transporte aussi **le courant** : celui de Magneta consomme l'électricité de son réseau, celui de Waxo la rend à son réseau, avec 20 % de pertes. Puissance limitée, augmentée par les recherches « Lien du Relais ».
- Deux habillages : le Relais de Waxo est un grand coffre de cire scellé, chandeliers aux coins, lueur chaude ; celui de Magneta est un anneau de bobines de cuivre autour d'un cœur noir, arcs violets.
- Les fluides ne passent pas : on les met en boîte ou en cartouche (objets).

## Magneta

### L'ambiance
Une planète au champ magnétique démesuré. **Aurore boréale permanente** (vert et violet), dunes de **sable noir de magnétite**, plateaux de **roche hématite** rouge sombre, orgues de **basalte**, et des **lacs de ferrofluide** : des miroirs noirs hérissés de pointes qui se dressent au passage des machines. Des **pierres d'aimant** géantes (monolithes) parsèment la carte. Pas d'eau, pas de charbon, pas de pétrole, pas de bois.

### Ressources
| Ressource | Nom interne | Usage |
| --- | --- | --- |
| Magnétite | `magneta-magnetite` | Minerai noir : fer et poudre de ferrite |
| Sable de monazite | `magneta-monazite` | Terres rares (néodyme), sur les rives |
| Mica | `magneta-mica` | Isolant de secours (substitut lent) |
| Cuivre | `copper-ore` | Bobinages |
| Ferrofluide | `magneta-ferrofluid` (fluide) | Pompé dans les lacs (`magneta-ferrofluid-lake`) |
| Pierre d'aimant | `magneta-lodestone` (rocher) | Se mine : magnétite + mica ; premier déclencheur |
| (avec Duo Stars) | étain, plomb, quartz | Comme sur Waxo |

### L'énergie
La **bobine de champ** (`magneta-field-coil`, 3×3) produit de l'électricité à partir du champ de la planète, sans combustible. Sa production suit les **orages magnétiques** : quand l'aurore s'intensifie (cycle de la planète), elle produit plus. C'est le surplus de Magneta qui alimente Waxo.

### Chaîne principale (réaliste)
1. Magnétite → **four à induction** (`magneta-induction-furnace`, électrique, pas de combustible) → plaque de fer (+ poudre de ferrite).
2. Sable noir → **séparateur magnétique à tambour** (`magneta-magnetic-separator`) → magnétite, monazite.
3. Cuivre → fil → **bobineuse** (`magneta-coil-winder`) : fil isolé (`magneta-insulated-wire`), bobines (`magneta-coil`).
4. Poudre de ferrite → **aimanteur** (`magneta-magnetizer`) → aimant de ferrite (`magneta-ferrite-magnet`) ; plus tard monazite → oxyde de terres rares → aimant au néodyme (`magneta-neodymium-magnet`).
5. Ferrofluide → **bassin de ferrofluide** (`magneta-ferrofluid-basin`, ses pointes se dressent quand il travaille) : poudre de ferrite, plaques de fer sans minerai (50 ferrofluide → 5 plaques en 10 s, `magneta-ferrofluid-iron-plate`), joints, amortisseurs, refroidissement.
6. Pièces : électroaimant (`magneta-electromagnet`), moteur électrique (`magneta-electric-motor`), condensateur (`magneta-capacitor`), thermostat (`magneta-thermostat`), boussole (`magneta-compass`).
7. Science : **pack boussole** (`magneta-compass-pack`), une aiguille aimantée sur pivot. Les recherches de Magneta utilisent rouge + pack boussole, comme celles de Waxo utilisent rouge + pack bougie.

### Ennemis
Les **rampants de limaille** (`magneta-filing-crawler`, puis `magneta-filing-colossus` à partir de l'évolution 0,45) naissent des **nids de limaille** (`magneta-filing-nest`, contrôle de carte du même nom, à plus de 220 cases du départ). Aucune attaque pendant les 35 premières minutes passées sur Magneta ; ensuite, des raids réguliers visent les machines électriques qui travaillent, plus souvent la nuit, et un grand orage magnétique lance une grosse vague. Ils ne laissent rien (butin retiré en 0.6.6). Les nids n'absorbent pas la pollution : seules ces attaques comptent. Le colosse doit rester battable aux balles jaunes, les seules de l'acte I (affaibli en 0.6.2 : environ 93 balles, contre 2 250 avant) ; le nid demande environ 104 balles (138 avant la 0.6.6). Module `magneta_enemies`.

### Logistique et décor
Magneta a son propre jeu de logistique (module `magneta_logistics`) : pylônes à bobine, grand pylône, lampe d'aurore, caisses blindées, bras électromagnétique, mur de basalte. Le sol porte des touffes de limaille, des galets de magnétite, des éclats et colonnes de basalte, des paillettes de mica et des flaques de ferrofluide.

## Ce que chaque planète donne à l'autre (avec la vraie raison)

| De Waxo vers Magneta | Pourquoi c'est vrai | Substitut sur Magneta |
| --- | --- | --- |
| Fil de coton (`wax-o-cotton-thread`) | Le fil guipé coton isolait les bobinages anciens | Ruban de mica (lent, cher) |
| Papier paraffiné (`wax-o-paraffin-paper`) | Les condensateurs au papier paraffiné | Mica |
| Cartouche de cire (`wax-o-wax-cartridge`) | La paraffine refroidit l'électronique en fondant (matériau à changement de phase) | Ferrofluide, plus cher |
| Graisse de cire (`wax-o-wax-grease`) | Graisse des roulements | Aucun au-delà du jalon 2 |
| Carburant de navette (`wax-o-shuttle-fuel`) | La paraffine sert de carburant de fusée hybride | Aucun (rendez-vous) |

| De Magneta vers Waxo | Pourquoi c'est vrai | Substitut sur Waxo |
| --- | --- | --- |
| **Électricité** (par le Relais) | Waxo n'a aucune centrale | Les machines à combustible (plus lentes) |
| Moteur électrique (`magneta-electric-motor`) | Extracteur centrifuge de la miellerie, pompes, agitateurs | Manivelle, très lente |
| Aimant de ferrite (`magneta-ferrite-magnet`) | Agitateurs magnétiques, séparateurs | — |
| Thermostat (`magneta-thermostat`) | Coulée à température précise (60-85 °C) | Coulée à l'œil, plus de rebuts |
| Bobine (`magneta-coil`) | Fondoir à induction | Fondoir à combustible |
| Moteur électrique | Carrousel de trempage (les cadres de mèches tournent dans la cire) | Version locale ×4 |
| Thermostat | Étuve de cure (une cure se fait à température stable) | Version locale ×4 |
| Aimant de ferrite | Recycleur : l'aimant retire les pieds de mèche en acier des chutes | Version locale ×4 |
| Boussole (`magneta-compass`) | Guidage de la navette (`wax-o-shuttle-guidance`) | Aucun (rendez-vous) |

## Synchroniser sans bloquer

- **La recherche est commune et ne fait qu'une chose à la fois.** L'acte I s'appuie donc surtout sur des **recherches à déclencheur** (faire quelque chose débloque la suite), qui avancent en parallèle sur les deux planètes, et sur peu de recherches de labo.
- **Jalons du duo** : quelques recherches demandent rouge + pack bougie + pack boussole. Il faut s'envoyer des packs par le Relais pour les faire. Elles ouvrent la seconde moitié de chaque planète.
  1. **Premier contact** : Waxo reçoit 20 MW par le Relais au lieu de 2 MW.
  2. **Échange régulier** : les machines électriques de Waxo, les recettes « nobles » de Magneta (avec les objets de Waxo).
  3. **Grand départ** : les navettes. Chaque navette demande une pièce de l'autre planète ; on part ensemble.
- Celui qui est en avance n'attend pas les bras croisés : chaque planète a du contenu qui ne dépend pas de l'autre (déco, optimisation, réserves pour l'autre).

## Difficulté asymétrique

Décidé le 4 novembre 2026. Les deux planètes avancent à peu près au même rythme. Magneta est jouée par le joueur le plus expérimenté (plus de 1000 h de Factorio), Waxo par la joueuse qui en a environ 200 : il sera sans doute en avance. **Les coûts des recettes et des recherches sont les mêmes des deux côtés.** La difficulté en plus de Magneta est dans l'échange :

- **Magneta envoie plus qu'elle ne reçoit.** Waxo envoie 5 sortes d'objets (fil de coton, papier paraffiné, cartouches, graisse, carburant de navette) ; Magneta en envoie 7 (moteurs, aimants, thermostats, bobines, condensateurs, boussoles) en plus du courant, et pour plus de bâtiments de Waxo.
- **Magneta nourrit deux bases** : tout le courant de Waxo vient de ses bobines de champ, avec 20 % de pertes, et la production baisse le jour (orages plus faibles). Il faut prévoir des accumulateurs.
- **Ligne de courant dès le départ** : Waxo reçoit 2 MW avant le premier jalon (relevé le 20/12/2026 : 320 kW étaient trop justes), puis 20 MW, puis plus de limite avec l'unique « Lien du Relais » (décidé le 20/12/2026). Le Relais ne prend que le surplus de Magneta (priorité d'accumulateur), à débit régulier ; si ce surplus ne suffit pas, il puise dans les volants d'inertie et accumulateurs de son réseau, sans réserve (décidé le 22/12/2026).
- **Le pack rouge attend la première coulée de Waxo** (10 bougies). Magneta a de quoi faire en attendant : ses quatre premières recherches à déclencheur (pierre d'aimant, bobine de champ, fonte de la magnétite, bobinage) et la mise en place du courant pour les deux planètes.
- À venir : les ennemis de Magneta (rampants de limaille) seront plus durs que les frelons et papillons de Waxo.

## Acte III et clés de Duo Stars

Décidé le 4 novembre 2026. Après Lumen, chacun peut revenir sur sa planète (ou visiter celle de l'autre) par plateforme. Chaque planète y monte son industrie de pointe, avec un nouveau pack, une recherche verrou qui ouvre les planètes intérieures, et une **clé** qui entre dans les bâtiments de niveau 5 de Duo Stars. **Chaque bâtiment de niveau 5 est fait d'un châssis et d'une carte de commande : le châssis demande la clé de Waxo, la carte celle de Magneta.** Les deux planètes restent liées : chacune a besoin d'un produit de l'autre (avec un substitut local plus cher, comme à l'acte I).

### Waxo : la cire perdue (module `lostwax`)
- Le pétrole arrive de Nauvis en barils. **Colonne sous vide** (`wax-o-vacuum-column`, 4×4) : pétrole → gatsch (`wax-o-slack-wax`). **Déshuileuse** (`wax-o-dewaxer`, 3×3) : gatsch → paraffine (`wax-o-paraffin`), microcristalline (`wax-o-microcrystalline-wax`), vaseline (`wax-o-petrolatum`).
- **Cire de fonderie** (`wax-o-foundry-wax`) : paraffine + microcristalline + carnauba + cire d'abeille (le vrai mélange des fonderies).
- **Fonderie à la cire perdue** (`wax-o-lost-wax-foundry`, 5×5) : modèle injecté (`wax-o-wax-pattern`) → grappe (`wax-o-wax-tree`) → carapace céramique (`wax-o-ceramic-shell`) → décirage (une partie de la cire revient) → coulée du titane → **pièce coulée en titane** (`wax-o-titanium-casting`), la clé.
- **Pack Cirière** (`wax-o-chandler-pack`) : une bougie sculptée (`wax-o-sculpted-candle`) en paraffine et cire d'abeille.
- **Pétrole à transporter** (allégé le 23 décembre 2026) : 100 pétrole → 10 gatsch, 30 paraffine fondue par bougie sculptée. Les 1 000 packs Cirière des deux dernières recherches demandent environ 86 barils de 500, soit 1 fusée (depuis Duo Stars 0.18.4 ; avant, avec des barils de 50 : 860 barils, 9 fusées).
- Recherches : `wax-o-paraffin-refining`, `wax-o-foundry-wax`, `wax-o-chandler-science`, `wax-o-investment-casting` ; le verrou `wax-o-lost-wax-casting` se fait avec le pack Cirière.

### Magneta : la maîtrise du champ (module `magneta_field`)
- **Four de frittage** (`magneta-sintering-furnace`, 4×4) : poudre NdFeB (`magneta-ndfeb-powder`) pressée sous champ pour aligner les grains, puis frittée sous vide → aimant fritté (`magneta-sintered-magnet`), le vrai procédé des aimants au néodyme.
- **Creuset froid à lévitation** (`magneta-levitation-melter`, 5×5) : le champ fait flotter et fond le titane de Lumen sans qu'il touche de creuset, donc sans le salir (procédé réel pour les métaux réactifs) → titane pur (`magneta-pure-titanium`).
- **Inductance de précision** (`magneta-precision-inductor`) : noyau fritté, bobinage, imprégnation, la clé.
- **Pack Lévitation** (`magneta-levitation-pack`) : une toupie qui lévite au-dessus d'un socle aimanté (`magneta-levitron`).
- Recherches : `magneta-sintering`, `magneta-levitation-melting`, `magneta-levitation-science`, `magneta-precision-inductors` ; le verrou `magneta-field-mastery` se fait avec le pack Lévitation.

### Ce que chacune donne à l'autre à l'acte III
| Échange | Pourquoi c'est vrai | Substitut |
| --- | --- | --- |
| Titane pur de Magneta → fonderie de Waxo | Le titane se coule fondu sous vide, sans creuset qui le pollue | Titane de Lumen directement, 4 fois plus cher |
| Microcristalline de Waxo → inductances de Magneta | Les bobinages s'imprègnent de cire microcristalline | Vernis au mica, 4 fois plus cher |

### Clés (déclarées à Duo Stars)
- Waxo : `wax-o-titanium-casting` ×2 dans `duo-stars-frame-5`.
- Magneta : `magneta-precision-inductor` ×2 dans `duo-stars-board-5`.

### Navette de Magneta
Le silo de départ a son habillage Magneta (`magneta-shuttle-silo`) : même rôle que celui de Waxo, mais en cuivre et basalte.

Le départ (0.6.8, `scripts/shuttle.lua`) : on monte à bord depuis la navette, et le compte à rebours part quand tout le monde est à bord. Si quelqu'un descend ou se déconnecte, il s'annule : on part tous, ou personne ne part. Seule la cargaison part ; ce que les joueurs portent reste dans le pas de tir, sauf leur armure.

## Noms partagés (contrat)

Préfixe `magneta-` pour Magneta, `wax-o-` pour Waxo, `wax-o-twin-` pour le lien entre les deux.

Modules (même système que `tools/CONTRACT.md`) : `magneta` (planète et chaîne), `twin` (départ, Relais, courant, bascule), `exchange` (dépendances croisées, chargé après `departure`).

- Planète `magneta` ; tuiles `magneta-black-sand`, `magneta-hematite-rock`, `magneta-basalt`, `magneta-ferrofluid-lake`, `magneta-ferrofluid-deep` ; rocher `magneta-lodestone`.
- Bâtiments Magneta : `magneta-field-coil`, `magneta-induction-furnace`, `magneta-magnetic-separator` (4×4), `magneta-coil-winder`, `magneta-magnetizer`, `magneta-ferrofluid-basin` (tous 3×3 sauf indiqué).
- Relais : `wax-o-twin-relay` (5×5), le seul `linked-container`, posé sur les deux planètes (Factorio ne partage un inventaire qu'entre entités du même nom) ; `wax-o-twin-relay-wax-o` et `wax-o-twin-relay-magneta` sont ses deux habillages, dessinés par-dessus. Tout ce qui remplit ou lit le Relais vise `wax-o-twin-relay`.
- Objets Magneta : `magneta-magnetite`, `magneta-monazite`, `magneta-mica`, `magneta-ferrite-powder`, `magneta-mica-tape`, `magneta-insulated-wire`, `magneta-coil`, `magneta-ferrite-magnet`, `magneta-rare-earth-oxide`, `magneta-neodymium-magnet`, `magneta-electromagnet`, `magneta-electric-motor`, `magneta-capacitor`, `magneta-thermostat`, `magneta-compass`, `magneta-compass-pack` ; fluide `magneta-ferrofluid`.
- Objets d'export de Waxo (créés par `exchange`) : `wax-o-paraffin-paper`, `wax-o-wax-cartridge`, `wax-o-wax-grease`.
- Recherches : `magneta-compass-science` ; jalons `wax-o-twin-first-contact`, `wax-o-twin-exchange`, `wax-o-twin-noble-recipes`, `wax-o-twin-departure` ; « Lien du Relais » `wax-o-twin-relay-link-1` (un seul niveau, retire la limite).
- Graphismes : `graphics/entity/<entité>/`, `graphics/icons/<nom>.png`, `graphics/technology/<recherche>.png`, `graphics/terrain/magneta/`, `graphics/planets/magneta.png` et `starmap-magneta.png`.

## Niveaux des bâtiments

Décidé le 4 novembre 2026. Les machines des deux planètes ont leurs niveaux 2 à 6, fabriqués par Duo Stars avec ses châssis et cartes de commande (champ `tiers` de la fiche, `prototypes/world.lua` ; règles dans `..\duo-stars\docs\ADDONS.md`). Les sciences sont celles de Duo Stars : le niveau 2 demande le pack vert, donc **pas de niveau 2 prévu à l'acte I** (la science verte est faisable sur Magneta, mais rien ne la demande) ; on les recherche sur Nauvis et on les rapporte à l'acte III. Un niveau garde l'énergie de son bâtiment (le séchoir à feuilles reste à combustible) et ses conditions de surface (la cire perdue reste sur Waxo). Les niveaux prennent une teinte douce de leur couleur.

| Groupe (une recherche par niveau) | Bâtiments | Sciences |
| --- | --- | --- |
| Atelier de bougies `wax-o-candle-making` | Fondoir → fondoir à induction, ligne de coulée → ligne au thermostat (les niveaux suivants partent de la version électrique), marmite de mélange, étuve de cure, filature à mèches | Duo (vert dès le niveau 2) |
| Huiles et cires végétales `wax-o-oils` | Décortiqueuse, presse à vis, raffinerie d'huile, hydrogénateur, électrolyseur, réacteur à biodiesel, miellerie, fermenteur, alambic | Duo |
| Cire perdue `wax-o-lost-wax` | Colonne sous vide, déshuileuse, fonderie à la cire perdue, séchoir à feuilles, carrousel de trempage | Après Lumen : `{1, 4, 4, 5, 5, 6}` |
| Ateliers magnétiques `magneta-magnetics` | Four à induction, séparateur magnétique à tambour, bobineuse, aimanteur, bassin de ferrofluide | Duo |
| Frittage et lévitation `magneta-field` | Four de frittage, creuset froid à lévitation | Après Lumen : `{1, 4, 4, 5, 5, 6}` |

Depuis le 5 novembre 2026, chaque famille dit aussi son **métier** (champ `trade`, voir « Refonte de Nauvis » plus bas) : chaque niveau demande en plus la pièce métier de Duo Stars de son niveau.

Sans niveaux : la ruche et le cérificateur solaire (pilotés par script), la bobine de champ (sa production vient du script), le moulin à pigments (petit débit), le Relais et les silos. Les recherches de niveaux portent le badge de leur planète en bas à gauche (le numéro du niveau est en bas à droite).

## Matrice des échanges

Module `exchange` (`prototypes/exchange.lua`, `prototypes/exchange_updates.lua`, `locale/*/exchange.cfg`, `tools/selftest/exchange.lua`). Tout ce qui touche Magneta est vérifié avant usage : une recette dont un objet, une catégorie ou une machine manque est simplement omise.

### Waxo sans électricité
- La **chaudière à biomasse** et le **générateur au biodiesel** disparaissent (recettes, objets et bâtiments cachés, retirés de « Charbon de coque » et « Biocarburants »). Le biodiesel reste : il fait le carburant de navette.
- Aucun bâtiment de type `generator`, `burner-generator`, `solar-panel` ou `fusion-generator` ne se pose sur Waxo (condition `duo-stars-world-wax-o` ≤ 0, ajoutée à l'étape data-updates, sauf les noms `wax-o-twin-*` du Relais). Les accumulateurs restent permis.
- Avant le Premier contact, Waxo vit du feu : fondoir et ligne de coulée à combustible. **« Champs » (`wax-o-fields`) demande le Premier contact** : la première machine électrique de Waxo arrive avec le courant du Relais.
- L'astuce « courant » est réécrite : le courant vient de Magneta.

### Ce que Waxo exporte (coulé sur la ligne de coulée, ozokérite fondue 60-85 °C)
| Objet | Recette | Débloqué par |
| --- | --- | --- |
| Papier paraffiné `wax-o-paraffin-paper` | 4 paille + 10 ozokérite fondue → 4 | Premier contact |
| Cartouche de cire `wax-o-wax-cartridge` | 1 boîte (étain, sinon fer) + 20 ozokérite fondue → 1 | Échange régulier |
| Graisse de cire `wax-o-wax-grease` | 1 boîte + 10 ozokérite fondue + 20 huile de colza → 2 | Échange régulier |

L'ozokérite est une paraffine naturelle (raffinée, c'est la cérésine, qui isolait les câbles avant la paraffine de pétrole).

### Recettes nobles de Magneta
Quand la recette de Magneta existe, la recette noble en est une copie modifiée ; sinon, une recette autonome.
| Recette | Ce qui change | Débloqué par |
| --- | --- | --- |
| `magneta-insulated-wire-cotton` | Le ruban de mica remplacé par du fil de coton (moitié moins), deux fois plus rapide | Premier contact |
| `magneta-capacitor-paraffin-paper` | Le mica remplacé par du papier paraffiné, deux fois plus de condensateurs | Premier contact |
| `magneta-ferrite-magnet-wax-cooled` | + 1 cartouche (rendue à 80 %), 2,5 fois plus rapide | Échange régulier |
| `magneta-iron-plate-wax-cooled` | Copie de la fonte de magnétite au four à induction, + 1 cartouche (rendue à 80 %), deux fois plus rapide ; omise si le four est un `furnace` (un seul ingrédient) | Échange régulier |
| `magneta-electric-motor-greased` | + 1 graisse, deux fois plus de moteurs | Échange régulier |
| `magneta-thermostat-wax-pellet` | 4 cuivre + 2 fer + 1 cartouche → 4 thermostats (thermostat à pastille de cire) | Échange régulier |
| `magneta-ferrofluid-oleic` | 5 poudre de ferrite + 1 graisse → 50 ferrofluide (l'acide oléique du colza) | Échange régulier |

### Ce que Waxo prend à Magneta
Depuis la 0.6.0, les pièces de Magneta remplacent une partie de l'acier, des engrenages et des circuits des machines de Waxo, **sans version locale** (table `MACHINES` de `prototypes/path.lua`).

| Pièce | Machines |
| --- | --- |
| Moteur électrique | Raffinerie d'huile, hydrogénateur, filature, moulin à pigments, miellerie, réacteur à biodiesel, carrousel de trempage (×2), pompe (`wax-o-pump-motor`) |
| Aimant de ferrite ×2 | Décortiqueuse, marmite de mélange |
| Thermostat | Raffinerie d'huile (×2), hydrogénateur, alambic, étuve de cure, fermenteur, réacteur à biodiesel, **ligne de coulée au thermostat** (×2, électrique, vitesse 1,5) |
| Bobine et condensateur | Électrolyseur (×2 et ×2), **fondoir à induction** (×4 et ×2, électrique, vitesse 2) |
| Boussole ×1 | Système de guidage de la navette |

Une machine n'est débloquée qu'après la recherche qui donne ses pièces (`magneta-magnetism` pour « Champs », `magneta-motors` pour le raffinage et la miellerie). Les deux machines électriques remplacent les anciennes par amélioration (`next_upgrade`).

### Jalons du duo (rouge + pack bougie + pack boussole)
| Recherche | Coût | Prérequis | Débloque |
| --- | --- | --- | --- |
| `wax-o-twin-first-contact` | 20 × 15 s | Pack bougie, pack boussole | Le courant du Relais (lu par le script `twin`), papier paraffiné, fil guipé coton, condensateur au papier |
| `wax-o-twin-exchange` | 50 × 20 s | Premier contact, raffinage des huiles | Cartouche, graisse, fondoir à induction, ligne au thermostat, recettes nobles |
| `wax-o-twin-departure` | 100 × 30 s | Échange régulier, `wax-o-shuttle` | Guidage et navette (retirés de `wax-o-shuttle`, qui garde coque et carburant), et les recettes de Magneta |

### Le grand départ
- La navette se pose sur Waxo **ou** Magneta : propriété cachée `wax-o-twin-launch-site` (1 sur les deux planètes) au lieu de la pression de Waxo.
- Waxo : le guidage demande une boussole de Magneta.
- Magneta : `wax-o-shuttle-hull-magneta` (acier, mica, cuivre), `wax-o-shuttle-guidance-magneta` (au bassin de ferrofluide : circuits, fil isolé, boussole, magnétomètre, 50 ferrofluide, 2 graisses de Waxo, 2 packs boussole), `wax-o-shuttle-silo-magneta` (10 coques, **10 carburants de Waxo**, 4 guidages, 40 acier, 10 électroaimants, 10 aimants au néodyme, 4 transformateurs, 2 volants d'inertie). Chaque navette demande donc une pièce de l'autre planète.

## Tout sert à la suite (0.6.0)

Décidé le 22 décembre 2026, après les premières heures de jeu à deux. **Aucune ligne facultative** : ce qu'une recherche débloque sert à une étape suivante, aide à construire la planète, ou améliore ce qu'on utilise déjà. Et les deux planètes avancent au même rythme. Tout est dans `prototypes/path.lua`, chargé après les modules.

### Ce que devient chaque ligne de Waxo
| Ligne | Sert à |
| --- | --- |
| Soja | Cire des bougies fines ; ses coques font les panneaux de la navette ; ses bougies en pot font deux packs Chandelle au lieu d'un |
| Colza | Biodiesel de la navette, graisse pour Magneta, fleurs des ruches |
| Coton, lavande, couleurs, cure | Le pack Atelier (mèche tressée, cire parfumée versée directement) |
| Miel | Hydromel → alcool → biodiesel → carburant des deux navettes |
| Cire d'abeille | Coque de la navette, puis cire de fonderie et bougie sculptée |
| Glycérine | Colle des panneaux |
| Carnauba, trempage | **Au retour sur Waxo** (acte III) : cire de fonderie, bougie sculptée |

Retirés : tournesol, coco et charbon de coque, jasmin, cire de colza, bougies en cire d'abeille, propolis, mèches calibrées fines et moyennes, refroidisseur, second choix et recyclage, bougies de paraffine autres que la sculptée. Leurs prototypes sont **cachés, pas supprimés**, et leurs recettes restent débloquées hors de vue (une machine s'arrête si sa recette est verrouillée) : dans une partie en cours, les machines déjà posées marchent encore. Les anciennes recettes `-local` et `-precise` passent à la recette normale (`migrations/wax-o_0.6.0.json`). Pour `twin-report.py`, utiliser `--as-dumped` : les prérequis changent dans `path.lua`.

Le carburant de navette se met en bonbonne dans le réacteur à biodiesel : la machine d'assemblage 2, seule à prendre un fluide avant, demande la science verte et le bronze. Les deux sont faisables sur Magneta (il faut seulement 10 briques de Waxo pour le four à alliage), mais c'est un détour.

### Le tourteau (0.6.5)
Le pressage donne bien plus de tourteau que le feu n'en brûle. À l'acte I il sert aux tours agricoles et de combustible ; à l'acte III, la recherche « La carnauba » donne la **terre enrichie** (`wax-o-enriched-soil`, 50 tourteaux + 10 pierres → 10 cases) : une copie de la terre grasse à poser sur le sol sec de Waxo (pas sur le sable de la côte), et qui se reprend. `prototypes/path.lua`.

### Partir l'esprit libre (0.6.3)
Recherche commune « Réparation de campagne » (`wax-o-twin-field-repair`, 75 × 20 s, rouge + bougie + boussole, après le Premier contact) : la tourelle réparatrice 1 du mod facultatif `duo-stars-qol` (sans lui, ni recherche ni recette), avec une recette sans circuit avancé (`wax-o-twin-repair-turret`), sur Waxo et Magneta seulement. La recherche bleue de la tourelle reste pour les autres planètes et les niveaux suivants. La tourelle répare, elle ne reconstruit pas ce qui est détruit.

### Ce que devient chaque ligne de Magneta
Volants d'inertie et transformateurs vont dans la navette ; le magnétomètre et le ferrofluide dans son guidage. Depuis la 0.6.1, les volants se posent aussi sur Nauvis, et nulle part ailleurs (les autres planètes ont les accumulateurs) : emportés dans la navette, ils gardent le courant des premiers panneaux solaires de Nauvis. Leurs paliers ne se font que sur Magneta. Un Relais sur Nauvis (objets ou courant) a été écarté.

**Grande bobine de champ** (`magneta-big-field-coil`, 5×5, 0.6.1) : 1,6 MW à minuit (quatre bobines), 1,2 MW à midi (six bobines), 2,4 MW dans un grand orage. Deux bobines de champ, deux transformateurs et dix aciers ; recherche `magneta-big-field-coil` (60 × 25 s, rouge + boussole) après la Haute tension. Elle n'est pas sur le chemin de la navette : elle remplace les longues rangées de bobines, car Waxo saute à midi, quand le surplus de Magneta tombe de moitié. Équilibrage : table `COILS` de `scripts/magneta.lua`.

### Chiffres de l'acte I (mesurés sur le dump de la 0.6.0)
| | Waxo avant | Waxo après | Magneta |
| --- | ---: | ---: | ---: |
| Recherches propres jusqu'au Grand départ | 24 | 19 | 13 |
| Secondes de labo | 19 150 | 14 350 | 19 175 |
| Déblocages | 124 | 80 | 36 |

Les chapitres suivants sont l'historique : ils parlent de lignes retirées depuis.

## Rythme des deux planètes

Mesuré le 4 novembre 2026 avec `python tools/twin-report.py` (lit `.test/data-raw-dump.json`, écrit `tools/build/twin-report.md` et `tools/build/twin-report.html`, avec des barres). Pour chaque planète, l'outil suit l'acte I jusqu'à chaque jalon du duo, puis l'acte III jusqu'aux deux verrous, et compte : les recherches à déclencheur, les recherches de labo (packs × nombre, secondes de labo), le coût brut et les secondes d'artisanat des packs, la mise en place (un exemplaire de chaque bâtiment débloqué, posé par la planète qui s'en sert) et ce que chaque planète fabrique pour l'autre. Il n'utilise que les recettes faisables sur la planète (ressources, conditions de surface) et débloquées à l'étape. Les recherches communes et les jalons comptent pour moitié de chaque côté. Rien n'a été changé dans les prototypes : ce sont des propositions.

### Ce qui ne va pas (à corriger avant d'équilibrer)

1. **Des prérequis disparaissent au chargement.** Les fonctions `tech` de `coast.lua`, `workshop.lua`, `lostwax.lua` (et `magneta_logistics.lua`, sans effet ici) ne gardent un prérequis que si `data.raw.technology[nom]` existe déjà ; or les recherches du même `data:extend` n'existent pas encore. 17 recherches perdent ainsi un ou plusieurs prérequis : `wax-o-fragrance`, `wax-o-colours`, `wax-o-curing`, `wax-o-workshop-science`, `wax-o-carnauba`, `wax-o-shell-charcoal`… n'ont **plus aucun prérequis** et se font juste après le pack bougie, et la chaîne de l'acte III (`wax-o-foundry-wax` → `wax-o-chandler-science` → `wax-o-investment-casting`) est coupée. Correction : filtrer les prérequis après le `data:extend` (ou garder sans filtre ceux du même lot). Le rapport remet ces prérequis par défaut (`--as-dumped` pour les chiffres tels que chargés).
2. **Deux recettes de Waxo attendent une recherche verte.** `iron-stick` (cadre vide de la ruche, perche à jonc) et `landfill` (tour agricole de « Champs ») ne se débloquent qu'avec `railway`/`electric-energy-distribution-1` et `landfill`, qui demandent le pack vert. Sans elles, pas de ruche, donc ni miel, ni hydromel, ni biodiesel, ni carburant de navette : **le Grand départ est impossible dans l'acte I.** Correction : débloquer `iron-stick` avec `wax-o-rushlights`, et retirer le remblai de `wax-o-agricultural-tower` (ou le remplacer, par exemple par 4 briques).
3. **Waxo peut se passer de Magneta pour trois pièces.** Les machines et recettes de Magneta n'ont pas de condition de surface : Waxo peut faire des condensateurs (`magneta-capacitor-paraffin-paper`, à la main), des thermostats (`magneta-thermostat-wax-pellet`), des bobines (`magneta-coil` avec le fil guipé coton, dans une bobineuse posée sur Waxo) et, à l'acte III, le titane pur. Correction : déclarer dans la fiche de Magneta (`prototypes/world.lua`) `local_only = {recipes = {...}, entities = {...}}` avec les recettes et machines de Magneta (bobineuse, aimanteur, four à induction, bassin, four de frittage, creuset à lévitation, et les recettes de bobine, condensateur, thermostat, aimant, moteur).
4. **Prérequis implicites.** « Échange régulier » débloque la ligne au thermostat, mais le thermostat vient de `magneta-motors`, que rien n'exige ; `wax-o-shuttle` demande la cire de carnauba (`wax-o-carnauba`), que rien n'exige non plus. À ajouter : `magneta-motors` dans `wax-o-twin-exchange`, `wax-o-carnauba` dans `wax-o-shuttle`.

### Les chiffres (prérequis remis)

| Étape | Labo Waxo | Labo Magneta | Écart | Artisanat Waxo | Artisanat Magneta | Écart |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Premier contact | 450 s | 450 s | 0 % | 2 137 s | 3 298 s | 54 % |
| Échange régulier | 2 325 s | 1 425 s | 63 % | 6 953 s | 6 392 s | 9 % |
| Recettes nobles | 750 s | 750 s | 0 % | 3 319 s | 3 664 s | 10 % |
| Grand départ | 28,7 k s | 1 500 s | ×19 | 99,8 k s | 13,2 k s | ×7,5 |
| **Acte I en entier** | **32,2 k s** | **4,1 k s** | **×7,8** | **112 k s** | **27 k s** | **×4,2** |
| Verrous de l'acte III | 57,1 k s | 68,6 k s | 20 % | 134 k s | 190 k s | 42 % |

- Les packs se valent : bougie 11 bruts / 37 s, boussole 10 / 41 s, atelier 25 / 46 s ; à l'acte III, cirière 17 / 57 s et lévitation 13 / 56 s. Le déséquilibre vient du **nombre de recherches**, pas des recettes.
- Jusqu'à « Recettes nobles », les deux planètes vont du même pas. Le Premier contact coûte plus à Magneta (bobines de champ, four, bobineuse : le courant des deux bases), c'est voulu.
- **Le Grand départ casse tout** : Waxo doit faire 15 recherches de son arbre (ruche, coco, carnauba, biocarburants, mèches, parfums, couleurs, cure, pack atelier, navette : 27 k s de labo, 1 335 packs bougie, 250 packs atelier), Magneta aucune. Rien de l'arbre de Magneta après `magneta-motors` n'est demandé : `magneta-separation` et `magneta-rare-earths` ne servent qu'à l'acte III, `magneta-ferrofluid` à rien. Magneta aurait fini son acte I bien avant Waxo et attendrait, les mains vides, puisque seuls les packs bougie de Waxo font avancer la recherche commune.
- Les envois : Waxo envoie 5 sortes (fil de coton, papier, graisse, cartouches, carburant), Magneta 6 (bobines, aimants, boussoles, thermostats, condensateurs, moteurs). En quantité brute, Waxo envoie plus à l'acte I (le carburant de navette pèse lourd) ; à l'acte III, le pack lévitation (2 condensateurs) fait venir **~2 000 papiers paraffinés** de Waxo, alors que Magneta n'envoie presque rien (titane pur). L'idée « Magneta envoie plus » n'est vraie qu'en sortes, pas en volume.

### Propositions

À l'acte I (cible : moins de 30 % d'écart au Grand départ) :
- **Donner un vrai chemin à Magneta jusqu'au départ.** Ajouter `magneta-rare-earths` (qui amène `magneta-separation`) et `magneta-ferrofluid` aux prérequis de `wax-o-twin-departure` (+7,6 k s), et le justifier dans la navette : 10 aimants au néodyme (`magneta-neodymium-magnet`) dans `wax-o-shuttle-silo-magneta`, et des moteurs au ferrofluide dans son guidage.
- **Une recherche « navette » pour Magneta**, miroir de `wax-o-shuttle` : `magneta-shuttle`, 250 × 30 s, rouge + boussole, qui débloque la coque et le guidage de Magneta, prérequis du Grand départ (+7,5 k s).
- **Alléger le chemin de Waxo d'environ 7 k s** : `wax-o-shuttle` 250 → 150, `wax-o-biofuels` 150 → 100, `wax-o-carnauba` 100 → 60, `wax-o-curing`, `wax-o-hydrogenation`, `wax-o-fermentation` 75 → 50, `wax-o-workshop-science` 100 → 75.
- **Monter un peu Magneta** : `magneta-motors` 50 → 75, `magneta-separation` 75 → 100, `magneta-ferrofluid` 100 → 125, `magneta-rare-earths` 150 → 200.
- Ensemble : Waxo ~25 k s, Magneta ~22 k s (15 %). « Échange régulier » : ajouter `magneta-separation` à ses prérequis (Magneta 2 550 s contre 2 325 s), ou passer `wax-o-oil-refining` de 60 à 30.

À l'acte III : une fois `magneta-separation` et `magneta-rare-earths` passés dans l'acte I, Magneta tombe à ~63 k s contre 57 k s (10 %) ; rien d'autre à faire. Pour que Magneta envoie plus, faire entrer le titane pur dans un second objet de Waxo (par exemple le pack cirière), ou rendre le condensateur au papier moins intéressant pour le pack lévitation.

Relancer après chaque changement : `tools\test-load.ps1 -WithDuo` (Factorio fermé) pour refaire le dump, puis `python tools/twin-report.py`.

### Après les corrections du 4 novembre

Appliqué : les prérequis perdus au chargement sont rétablis (`data.lua` ne retire plus que les prérequis vraiment absents), les baguettes de fer arrivent avec les joncs, la tour agricole se fait sans remblai, les pièces et machines de Magneta ne se fabriquent que sur Magneta, l'échange régulier demande les moteurs de Magneta, la navette de Waxo demande la carnauba, une recherche « Navette de Magneta » (terres rares et ferrofluide) précède le Grand départ, et les recherches de Waxo de l'acte I sont allégées (navette 150, biocarburants 100, carnauba 60, cure, hydrogénation et fermentation 50, pack Atelier 75). Les coûts de Magneta n'ont pas changé.

Résultat (`python tools/twin-report.py`) : sur tout l'acte I, 25,4 k secondes de labo pour Waxo contre 16,2 k pour Magneta (avant : 32,2 k contre 4,1 k). Les verrous de l'acte III sont à 10 % d'écart. Waxo portait encore plus de recherche que Magneta à l'acte I.

### Équilibrage du 4 novembre (deuxième passe)

Décidé : un peu des deux. Waxo est encore allégée (navette 100, biocarburants 75, pack Atelier 60, parfum, cire parfumée et couleurs 40, raffinage d'huile 40). Magneta reçoit trois vraies étapes de plus à l'acte I (module `magneta_grid`), toutes avant « Navette de Magneta » :
- **Volants d'inertie** (`magneta-flywheel`, accumulateur 2×2) : un rotor qui tourne sur paliers magnétiques sous vide garde le surplus des orages. Recherche `magneta-flywheels`.
- **Magnétométrie** (`magneta-magnetometer`, radar) : la prospection magnétique, comme les géologues ; elle marque sur la carte les riches gisements de magnétite et de monazite. Recherche `magneta-magnetometry`.
- **Haute tension** (`magneta-transformer`, `magneta-transformer-station`) : le transformateur à noyau feuilleté ; la navette de Magneta en demande 4. Recherche `magneta-high-voltage`.

Résultat : sur tout l'acte I, 22,2 k secondes de labo de chaque côté. Il reste plus de fabrication sur Waxo (brut +38 %, temps de fabrication +21 %), ce qui va avec ses filières agricoles ; les verrous de l'acte III sont à 10 %. Les missions de Duo Stars restent sur Nauvis : aucune avant l'acte II.

## Refonte de Nauvis (5 novembre 2026)

Duo Stars 0.10.0 refait Nauvis (`..\duo-stars\docs\NAUVIS.md`) : pétrochimie (gaz, saumure, air), pièces métier dans chaque niveau de bâtiment, châssis réduits à 0,75, matière des niveaux dessinée sur les bâtiments, sonde de relevé pour chaque satellite, gisements profonds, chantiers de Nauvis. Ce que Waxo & Magneta en fait :

### Métiers des familles

Chaque famille de la fiche (`prototypes/world.lua`) dit son métier, d'après ce que fait le bâtiment, comme les familles de Duo Stars (`lines.lua`) :

| Métier (pièce de Duo) | Waxo | Magneta |
| --- | --- | --- |
| Mécanique (roulement) | Ligne de coulée, carrousel de trempage, filature à mèches, recycleur de bougies, décortiqueuse, presse à vis, miellerie (extracteur centrifuge) | Séparateur magnétique à tambour |
| Fluides (bloc de vannes) | Marmite de mélange, refroidisseur de cire, raffinerie d'huile, hydrogénateur, cuve de winterisation, électrolyseur (comme la cellule chlore-soude de Duo), réacteur à biodiesel, fermenteur, alambic, colonne sous vide, déshuileuse | Bassin de ferrofluide |
| Électricité (stator) | — | Bobineuse, aimanteur (comme l'usine électromagnétique de Duo) |
| Chaleur (réfractaire) | Fondoir, étuve de cure, séchoir à coprah, four à charbon, fonderie à la cire perdue | Four à induction, four de frittage, creuset froid à lévitation |

Matière des niveaux (`material`) : laissée par défaut (d'après la taille). Aucun bâtiment des deux planètes n'est un mât ni un sprite qui tourne avec sa direction.

### Variantes locales des pièces métier

Déclarées dans la fiche (`variants`) : réservées à leur planète, débloquées par la même recherche que la pièce de Duo (`duo-stars-tier-N-components`, faite sur Nauvis). Chaque planète fait mieux la pièce de son métier. On les a prises aux niveaux 2 et 3, ceux qu'on fabrique en grand nombre à l'acte III ; à partir du niveau 4, les pièces sont surtout des métaux des satellites (titane, Argenfer…), que ni l'une ni l'autre ne remplace.

| Recette | Planète | Ingrédients → produit | Pièce de Duo (pour 2) |
| --- | --- | --- | --- |
| `wax-o-greased-bearing-2` (roulement graissé) | Waxo | 3 bronze, 1 acier, 1 graisse de cire → 2 roulements 2 (4 s) | 4 bronze, 2 acier |
| `wax-o-greased-bearing-3` | Waxo | 5 bronze, 1 acier, 2 graisses de cire → 2 roulements 3 (6 s, sans fluide) | 6 bronze, 2 acier, 40 lubrifiant |
| `magneta-wound-stator-2` (stator bobiné) | Magneta | 2 bobines, 3 plaques de fer → 2 stators 2 (4 s) | 16 fils d'étain, 4 fer |
| `magneta-wound-stator-3` (isolé au mica) | Magneta | 3 bobines, 2 rubans de mica, 2 acier → 2 stators 3 (6 s) | 16 fils d'étain, 2 PVC, 2 acier |

- Pourquoi c'est vrai : une bague en bronze garnie de graisse tourne sans bain d'huile ni bague en acier (palier lisse graissé) ; le mica est l'isolant des bobinages qui chauffent (classe H), mieux qu'une gaine en PVC.
- Le stator se fait avec les bobines plutôt qu'avec le moteur électrique de Magneta : le moteur contient déjà un stator, la bobine est la bonne pièce.
- Le roulement 3 de Waxo n'a pas besoin de lubrifiant, mais Waxo pouvait déjà en faire (lubrifiant à partir du biolubrifiant de colza) : la variante est moins chère, pas indispensable.
- Les recettes se font à la main ou en machine d'assemblage, sans fluide.

### Acte III et équilibre des jumelles

`python tools/twin-report.py`, Normal, avant (dump avec Duo 0.9.0) et après (Duo 0.10.0, avec les métiers et les variantes) :

| Étape | Labo Waxo | Labo Magneta | Artisanat Waxo | Artisanat Magneta |
| --- | ---: | ---: | ---: | ---: |
| Acte I entier | 22,2 k s → 22,2 k s | 22,2 k s → 22,2 k s | 84,4 k s → 84,3 k s | 69,9 k s → 69,9 k s |
| Grand départ | 19,0 k s → 19,0 k s | 19,6 k s → 19,6 k s | 72,2 k s → 72,2 k s | 56,6 k s → 56,6 k s |
| Verrous de l'acte III | 57,1 k s → 57,1 k s | 63,0 k s → 63,0 k s | 134,1 k s → 134,1 k s | 177,4 k s → 177,4 k s |

Rien ne bouge, et c'est attendu :
- **Acte I** : aucune science verte avant Nauvis, donc rien de la pétrochimie ni des pièces métier.
- **Acte III** : aucune recette de Waxo ou de Magneta n'utilise ce que Duo a changé (plaquettes, plastique, carburant pour fusée, alliages refroidis au glycol, châssis et cartes 3). Ce qui vient de Nauvis reste le même : barils de pétrole brut et d'huile légère pour la colonne sous vide de Waxo (~3 400 barils), titane de Lumen pour le creuset de Magneta (~1 250 plaques), quelques circuits avancés et processeurs. Aucune recette n'est devenue impossible, aucune ne demande un fluide de Nauvis sur Waxo ou Magneta.
- Les niveaux 2 à 6 des bâtiments ne sont pas sur le chemin des verrous : ils demandent maintenant aussi leurs pièces métier, faites sur Nauvis (ou, aux niveaux 2 et 3, avec les variantes ci-dessus).
- **Navettes et départ** : inchangés. Le carburant de navette reste au biodiesel de Waxo ; le carburant pour fusée à l'acide nitrique ne concerne que le départ de Nauvis. Les sondes de relevé ne se font que sur Nauvis (ni Waxo à 1 100, ni Magneta à 900) : c'est l'affaire de l'acte II bis, pas des jumelles.
- Les étapes du voyage (`lumen`, `inner-planets`) gardent leurs recherches : verrous et découvertes de Waxo et Magneta restent en place (test de chargement passé).

### Séparateur d'air sur Waxo et Magneta

Le séparateur d'air de Duo marche à une pression d'au moins 800 : Waxo (1 100) et Magneta (900) peuvent donc faire de l'oxygène et de l'azote. **On le garde** : il y a de l'air sur les deux planètes, et le séparateur ne prend que de l'électricité. Sur Waxo, c'est le courant de Magneta (par le Relais) qui le fait tourner, ce qui va avec l'idée des jumelles. Il arrive de Nauvis avec sa recherche bleue, donc jamais à l'acte I. L'hydrogène reste propre à Waxo (électrolyseur) : Nauvis n'en fait pas.

### Un produit de Nauvis à l'acte III ?

Pas ajouté. Les deux bâtiments de l'acte III qui le prendraient vraiment (glycol pour refroidir les moules d'injection de la fonderie, azote pour broyer la poudre NdFeB au four à induction) n'ont pas d'entrée de fluide, et leur en donner une demande de refaire leurs graphismes. Les deux planètes dépendent déjà de Nauvis à l'acte III (pétrole pour Waxo, titane de Lumen pour Magneta), et maintenant aussi par les pièces métier de leurs niveaux. À reprendre si un bâtiment de l'acte III reçoit une entrée de fluide : la poudre NdFeB broyée sous azote est le meilleur candidat (c'est le vrai procédé).
