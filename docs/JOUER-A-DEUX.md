# Jouer à deux à Waxo & Magneta

Ce guide est pour nous deux : une partie à deux, chacun sur son PC. Lui héberge et joue Magneta, elle joue Waxo. Comptez dix minutes pour tout installer.

## 1. Installer les mods (sur les deux PC)

Il faut **deux mods**, et **les mêmes versions** sur les deux PC :

- **Duo Stars** : `duo-stars_<version>.zip`
- **Waxo & Magneta** : `wax-o_<version>.zip`

Les zips se fabriquent sur le PC de développement :

```powershell
powershell -ExecutionPolicy Bypass -File ..\duo-stars\tools\package.ps1
powershell -ExecutionPolicy Bypass -File tools\package.ps1
```

Ils arrivent dans le dossier `dist\` de chaque mod.

Sur chaque PC :

1. Fermez Factorio.
2. Ouvrez le dossier des mods : touche Windows + R, tapez `%APPDATA%\Factorio\mods`, Entrée.
3. Copiez-y les deux zips, **sans les décompresser**.
4. S'il y a d'anciennes versions (`wax-o_0.2.0.zip`...) ou un dossier `wax-o` / `duo-stars`, supprimez-les.
5. Lancez Factorio, menu **Mods** : cochez Space Age, Duo Stars et Waxo & Magneta, puis redémarrez quand le jeu le demande.

Le plus simple : **tous les deux avec les zips**. Le PC de développement peut aussi utiliser les liens vers les dépôts (voir le README), mais alors le moindre changement dans le code empêche l'autre PC de rejoindre. Avant de jouer, refaites les zips et donnez les mêmes à l'autre PC.

## 2. Lancer la partie

**Celui qui héberge :**

1. Menu **Multijoueur** → **Héberger une nouvelle partie**.
2. Réglages de la carte : laissez les valeurs par défaut, sauf ce qui est dans la liste ci-dessous.
3. Dans les réglages du serveur, cochez la visibilité **Steam** (ou **LAN** si on est sur le même réseau).
4. Lancez la partie.

**Celle qui rejoint :**

- Avec Steam : dans la liste d'amis Steam, clic droit sur l'hôte → **Rejoindre la partie**. Ou bien, dans Factorio, **Multijoueur** → **Parcourir les parties**.
- Sur le même réseau : **Multijoueur** → **Rejoindre par adresse IP**, avec l'adresse du PC de l'hôte.
- Si Factorio parle de mods ou de réglages différents, c'est que les versions ne sont pas les mêmes : revenez à l'étape 1.

### Les réglages à vérifier

| Réglage | Où | Valeur |
| --- | --- | --- |
| Mode solo (Waxo & Magneta) | Réglages des mods, onglet Carte | **Décoché** : à deux, chacun reste sur sa planète |
| Difficulté (Duo Stars) | Réglages des mods, onglet Démarrage | **Normal** pour une première partie. Ce réglage doit être le même sur les deux PC |
| Missions (Duo Stars) | Réglages des mods, onglet Carte | Activées. Elles n'apparaissent que sur Nauvis, donc plus tard |

Les réglages « Démarrage » se changent depuis le menu principal (Réglages → Réglages des mods) et demandent un redémarrage du jeu. Ceux de l'onglet « Carte » se changent même en cours de partie.

## 3. Qui va où

Au tout début, une fenêtre propose les deux planètes. **Le premier qui clique choisit**, l'autre part automatiquement sur l'autre planète.

Comme l'hôte arrive le premier, c'est lui qui clique sur **Magneta**. Elle arrivera alors directement sur **Waxo**, sans rien avoir à choisir.

Chacun réapparaît sur sa propre planète s'il meurt, jusqu'au grand départ vers Nauvis.

## 4. Les 30 premières minutes

On partage **une seule recherche** pour les deux planètes, et elle ne fait qu'une chose à la fois. Parlez-vous avant de lancer une recherche au labo ! Au début, beaucoup d'étapes se débloquent toutes seules en faisant quelque chose.

### Sur Waxo (elle)

- [ ] Posez la foreuse à combustible sur l'**ozokérite** (la cire du sol). L'ozokérite brûle : c'est aussi votre combustible.
- [ ] Posez le four en pierre pour faire du fer et du cuivre.
- [ ] Au bord de l'eau, récoltez des **joncs** à la main : ils donnent les mèches et les petits poteaux.
- [ ] Suivez les recherches qui s'ouvrent : elles mènent au **fondoir** et à la **ligne de coulée**.
- [ ] Coulez vos premières bougies. **Dix bougies ouvrent le pack rouge**, pour les deux planètes : Magneta l'attend !
- [ ] Posez un petit poteau à côté du **Relais** : c'est par là qu'arrive le courant de Magneta.
- [ ] Plus loin, dans les plaines, récoltez à la main du soja et du colza : ce sont aussi des graines à semer.

### Sur Magneta (lui)

- [ ] Posez les **bobines de champ** et les poteaux du kit : c'est votre courant. Elles donnent peu à midi, beaucoup la nuit.
- [ ] Minez une **pierre d'aimant** (les grands rochers sombres) : elle débloque la suite.
- [ ] Foreuse électrique sur la **magnétite**, puis le **four à induction** : du fer, et de la poudre de ferrite qui ouvre le bobinage.
- [ ] Branchez le **Relais** au réseau avec un poteau : le courant part vers Waxo.
- [ ] Prévoyez des **accumulateurs** dès que possible : Magneta alimente les deux bases.
- [ ] Après 35 minutes, les **rampants de limaille** attaquent les machines qui travaillent, surtout la nuit : quelques tourelles avant.

## 5. Le Relais du duo

- Il y a un Relais sur chaque planète, près du point d'arrivée. Les deux partagent **le même coffre** : ce que l'un dépose, l'autre le prend aussitôt.
- Mettez des **filtres** sur les cases pour garder de la place à chaque objet. Les bras peuvent remplir et vider le Relais.
- Les fluides ne passent pas : mettez-les en barils, ou la cire en cartouches.
- Le Relais porte aussi le **courant**, dans un seul sens : de Magneta vers Waxo, avec 20 % de pertes. Waxo reçoit **2 MW** au début, **20 MW** après le jalon « Premier contact », puis **plus de limite** avec la recherche « Lien du Relais ». Le Relais ne prend que le courant dont Magneta n'a pas besoin.
- Ouvrez le Relais pour voir combien de courant passe.
- Waxo envoie du fil de coton, du papier paraffiné, des cartouches, de la graisse et plus tard le carburant de navette. Magneta envoie des moteurs, des aimants, des thermostats, des bobines, des condensateurs et des boussoles.
- Les machines de Waxo se construisent avec les moteurs, aimants, thermostats et bobines de Magneta : gardez-en quelques-uns d'avance dans le Relais.
- Les jalons du duo et les navettes demandent aussi l'autre planète : on part ensemble.

## 6. Signaler un bug

1. Notez ce qui s'est passé, et à peu près quand.
2. Sauvegardez la partie (Échap → **Sauvegarder**). Les parties sont dans `%APPDATA%\Factorio\saves`.
3. Copiez le fichier `%APPDATA%\Factorio\factorio-current.log` **avant de relancer Factorio** : il est remplacé à chaque lancement (l'ancien devient `factorio-previous.log`).
4. Envoyez la sauvegarde, le log et une capture d'écran si possible.

Si le jeu plante, c'est souvent l'hôte qui a le log le plus utile : envoyez les deux.

## Pour les essais (pas pour la vraie partie)

L'administrateur a quelques commandes de triche pour essayer vite le contenu. Chaque utilisation est annoncée dans le chat.

| Commande | Effet |
| --- | --- |
| `/twin-act 1`, `2` ou `3` | Toutes les recherches jusqu'à la fin de l'acte I, la fin de l'acte II, ou le début de l'acte III, et quelques objets |
| `/twin-power 5` | Le Relais porte 5 MW (`/twin-power off` pour revenir aux recherches) |
| `/twin-raid` | Un raid de limaille sur Magneta, tout de suite |
| `/twin-switch` | Aller sur l'autre planète |
