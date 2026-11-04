"""Workshop module texts (locale/<lang>/workshop.cfg)."""
from add_locale import merge

COLOURS_FR = {"rose": "rose garance", "blue": "bleu indigo", "yellow": "jaune ocre", "green": "vert-de-gris"}
COLOURS_EN = {"rose": "madder rose", "blue": "indigo blue", "yellow": "ochre yellow", "green": "verdigris green"}

MACHINES_FR = {
    "wax-o-spinning-mill": ("Filature à mèches", "File le coton puis tresse les fils : une mèche tressée brûle droit et se recourbe dans la flamme, ce qui l'empêche de charbonner."),
    "wax-o-dipping-carousel": ("Carrousel de trempage", "Plonge et ressort les mèches dans une cuve de cire, encore et encore : c'est ainsi que naissent les chandelles trempées, couche après couche. Pré-cire aussi les mèches."),
    "wax-o-pigment-mill": ("Moulin à pigments", "Broie les racines, les feuilles et les minéraux, puis disperse les pigments dans la cire : les copeaux colorants."),
    "wax-o-still": ("Alambic", "Distillation à la vapeur : la vapeur entraîne les essences de la lavande, puis se condense ; l'huile essentielle flotte sur l'hydrolat."),
    "wax-o-enfleurage-frame": ("Châssis d'enfleurage", "Des plaques de verre enduites de graisse végétale, couvertes de fleurs fraîches renouvelées chaque jour : la graisse capte le parfum des fleurs trop fragiles pour la vapeur."),
    "wax-o-blending-kettle": ("Marmite de mélange", "Mélange les parfums à leur huile porteuse, et le parfum à la cire chaude (80 à 90 °C) pour qu'il s'y lie bien."),
    "wax-o-wax-cooler": ("Refroidisseur de cire", "Ramène la cire parfumée à sa température de coulée. Trop chaude, elle se creuse en refroidissant ; trop froide, elle se décolle du pot."),
    "wax-o-curing-cabinet": ("Étuve de cure", "Une armoire tiède où les bougies fraîches mûrissent plus vite : la cire cristallise et le parfum s'y fixe."),
    "wax-o-candle-recycler": ("Recycleur de bougies", "Refond les bougies de second choix et les chutes, filtre la suie et retire les mèches : la cire et les pots repartent à l'atelier."),
}
MACHINES_EN = {
    "wax-o-spinning-mill": ("Wick spinning mill", "Spins cotton, then braids the threads: a braided wick burns straight and curls into the flame, so it does not mushroom."),
    "wax-o-dipping-carousel": ("Dipping carousel", "Dips wicks into a vat of wax and lifts them out, again and again: this is how dipped tapers are made, layer after layer. Also pre-waxes wicks."),
    "wax-o-pigment-mill": ("Pigment mill", "Grinds roots, leaves and minerals, then disperses the pigments in wax: dye chips."),
    "wax-o-still": ("Still", "Steam distillation: steam carries the lavender's essences, then condenses; the essential oil floats on the hydrosol."),
    "wax-o-enfleurage-frame": ("Enfleurage frame", "Glass plates spread with vegetable fat and covered with fresh flowers, renewed every day: the fat captures the scent of flowers too fragile for steam."),
    "wax-o-blending-kettle": ("Blending kettle", "Blends fragrances into their carrier oil, and fragrance into hot wax (80 to 90 °C) so it binds well."),
    "wax-o-wax-cooler": ("Wax cooler", "Brings scented wax down to its pouring temperature. Too hot, it sinks as it cools; too cold, it pulls away from the jar."),
    "wax-o-curing-cabinet": ("Curing cabinet", "A warm cupboard where fresh candles mature faster: the wax crystallises and the fragrance settles in."),
    "wax-o-candle-recycler": ("Candle recycler", "Melts down second-choice candles and scraps, filters out soot and removes wicks: the wax and the jars go back to the workshop."),
}
PLANTS_FR = {
    "wax-o-cotton-plant": ("Cotonnier", "Ses capsules s'ouvrent sur une bourre blanche : la fibre des mèches."),
    "wax-o-lavender-plant": ("Lavande", "Se distille à la vapeur ; se multiplie par boutures."),
    "wax-o-jasmine-plant": ("Jasmin", "Des fleurs trop fragiles pour l'alambic : leur parfum se capte par enfleurage."),
    "wax-o-madder-plant": ("Garance", "Ses racines donnent un rouge profond, adouci en rose dans la cire."),
    "wax-o-indigo-plant": ("Indigotier", "Ses feuilles, mises à fermenter dans l'eau, donnent le bleu indigo."),
}
PLANTS_EN = {
    "wax-o-cotton-plant": ("Cotton", "Its bolls open on white fluff: the fibre of wicks."),
    "wax-o-lavender-plant": ("Lavender", "Steam-distilled; grown from cuttings."),
    "wax-o-jasmine-plant": ("Jasmine", "Flowers too fragile for the still: their scent is captured by enfleurage."),
    "wax-o-madder-plant": ("Madder", "Its roots give a deep red, softened to rose in wax."),
    "wax-o-indigo-plant": ("Indigo", "Its leaves, fermented in water, give indigo blue."),
}

ITEMS_FR = {
    "wax-o-cotton": ("Coton graine", "Le coton tel qu'on le récolte : la fibre encore accrochée aux graines. L'égrenage les sépare."),
    "wax-o-cottonseed": ("Graines de coton", "Se sèment."),
    "wax-o-lavender": ("Lavande", "Fleurs fraîches. Se fanent : à distiller vite. Se bouturent aussi."),
    "wax-o-jasmine": ("Fleurs de jasmin", "Très fragiles : se fanent en quelques minutes. À poser sur le châssis d'enfleurage."),
    "wax-o-madder-root": ("Racines de garance", "Se replantent."),
    "wax-o-indigo-leaves": ("Feuilles d'indigotier", ""),
    "wax-o-indigo-seed": ("Graines d'indigotier", "Se sèment."),
    "wax-o-cotton-lint": ("Fibre de coton", "Le coton égrené, prêt à filer."),
    "wax-o-cotton-thread": ("Fil de coton", ""),
    "wax-o-braided-wick": ("Mèche tressée", "Trois fils tressés à plat : la mèche se courbe dans la flamme et se consume d'elle-même."),
    "wax-o-wick-tab": ("Pied de mèche", "La petite pastille de métal sertie au bas de la mèche : elle la tient droite et éteint la bougie avant le fond du pot."),
    "wax-o-calibrated-wick-small": ("Mèche calibrée fine", "Pré-cirée et sertie. Pour les chandelles et les petits diamètres."),
    "wax-o-calibrated-wick": ("Mèche calibrée", "Pré-cirée et sertie. Pour les bougies en pot. Trop fine, la bougie se creuse en tunnel ; trop grosse, elle fume et noircit le pot."),
    "wax-o-calibrated-wick-large": ("Mèche calibrée épaisse", "Pré-cirée et sertie. Pour les piliers, qui doivent fondre presque jusqu'au bord."),
    "wax-o-wooden-wick": ("Mèche en bois", "Une fine lame de bois : elle crépite doucement en brûlant, comme un feu de cheminée."),
    "wax-o-enfleurage-pomade": ("Pommade d'enfleurage", "La graisse chargée du parfum des fleurs, après des jours d'enfleurage."),
    "wax-o-ochre": ("Ocre", "Oxyde de fer broyé : jaune chaud."),
    "wax-o-verdigris": ("Vert-de-gris", "Le vert du cuivre."),
    "wax-o-second-choice-candle": ("Bougie de second choix", "Un cratère au centre, du givrage, une bulle contre le verre... Elle brûlerait bien, mais elle ne se vend pas : au recyclage."),
    "wax-o-candle-scraps": ("Chutes de cire", "Les coulures parées des chandelles, les fonds de cuve. Brûlent, ou se recyclent."),
    "wax-o-recovered-wax": ("Cire récupérée", "Refondue et filtrée : de la cire comme neuve."),
    "wax-o-fresh-crackling-candle": ("Bougie crépitante fraîche", "Doit encore curer."),
    "wax-o-crackling-candle": ("Bougie crépitante", "Mèche en bois et cire de soja parfumée : elle crépite."),
    "wax-o-dipped-taper": ("Chandelle trempée", "Trempée des dizaines de fois : de fines couches de cire, une flamme droite, presque sans coulure."),
    "wax-o-workshop-pack": ("Pack de science Atelier", "Une bougie de soja parfumée et colorée, mèche calibrée, curée : tout le savoir-faire de l'atelier dans un pot."),
}
ITEMS_EN = {
    "wax-o-cotton": ("Seed cotton", "Cotton as harvested: the fibre still clinging to the seeds. Ginning separates them."),
    "wax-o-cottonseed": ("Cottonseed", "Sown."),
    "wax-o-lavender": ("Lavender", "Fresh flowers. They wilt: distil them quickly. Also grown from cuttings."),
    "wax-o-jasmine": ("Jasmine flowers", "Very fragile: they wilt within minutes. Lay them on the enfleurage frame."),
    "wax-o-madder-root": ("Madder roots", "Replanted."),
    "wax-o-indigo-leaves": ("Indigo leaves", ""),
    "wax-o-indigo-seed": ("Indigo seeds", "Sown."),
    "wax-o-cotton-lint": ("Cotton lint", "Ginned cotton, ready to spin."),
    "wax-o-cotton-thread": ("Cotton thread", ""),
    "wax-o-braided-wick": ("Braided wick", "Three threads braided flat: the wick curls into the flame and trims itself."),
    "wax-o-wick-tab": ("Wick tab", "The small metal disc crimped at the foot of the wick: it holds it upright and puts the candle out before the bottom of the jar."),
    "wax-o-calibrated-wick-small": ("Thin calibrated wick", "Pre-waxed and tabbed. For tapers and small diameters."),
    "wax-o-calibrated-wick": ("Calibrated wick", "Pre-waxed and tabbed. For jar candles. Too thin and the candle tunnels; too thick and it smokes and blackens the jar."),
    "wax-o-calibrated-wick-large": ("Thick calibrated wick", "Pre-waxed and tabbed. For pillars, which must melt almost to the edge."),
    "wax-o-wooden-wick": ("Wooden wick", "A thin strip of wood: it crackles softly as it burns, like a fireplace."),
    "wax-o-enfleurage-pomade": ("Enfleurage pomade", "Fat loaded with the scent of flowers, after days of enfleurage."),
    "wax-o-ochre": ("Ochre", "Ground iron oxide: a warm yellow."),
    "wax-o-verdigris": ("Verdigris", "The green of copper."),
    "wax-o-second-choice-candle": ("Second-choice candle", "A sinkhole in the middle, frosting, a wet spot against the glass... It would burn fine, but it will not sell: to the recycler."),
    "wax-o-candle-scraps": ("Wax scraps", "Trimmed drips of tapers, vat bottoms. Burn them, or recycle them."),
    "wax-o-recovered-wax": ("Recovered wax", "Melted down and filtered: wax as good as new."),
    "wax-o-fresh-crackling-candle": ("Fresh crackling candle", "Still has to cure."),
    "wax-o-crackling-candle": ("Crackling candle", "Wooden wick and scented soy wax: it crackles."),
    "wax-o-dipped-taper": ("Dipped taper", "Dipped dozens of times: thin layers of wax, a straight flame, almost no drips."),
    "wax-o-workshop-pack": ("Workshop science pack", "A scented, coloured soy candle with a calibrated wick, cured: the whole craft of the workshop in one jar."),
}
FLUIDS_FR = {
    "wax-o-lavender-essential-oil": ("Huile essentielle de lavande", "Distillée à la vapeur. Très concentrée : elle se dilue dans une huile porteuse avant d'aller dans la cire."),
    "wax-o-hydrosol": ("Hydrolat", "L'eau florale qui sort de l'alambic avec l'huile essentielle. Repassée dans l'alambic, elle rend encore un peu d'huile : la cohobation."),
    "wax-o-absolute": ("Absolue de jasmin", "Le parfum de la pommade d'enfleurage, lavée à l'alcool. Le plus précieux des parfums."),
    "wax-o-fragrance-oil": ("Huile parfumée", "Un parfum prêt pour la cire. Se mêle à la cire chaude, entre 80 et 90 °C, à environ 10 % : au-delà de 10 à 12 %, le parfum ressue en gouttes à la surface."),
    "wax-o-scented-soy-wax": ("Cire de soja parfumée", "Parfumée à 85 °C, elle se coule entre 55 et 65 °C, après le refroidisseur."),
}
FLUIDS_EN = {
    "wax-o-lavender-essential-oil": ("Lavender essential oil", "Steam distilled. Very concentrated: diluted in a carrier oil before it goes into wax."),
    "wax-o-hydrosol": ("Hydrosol", "The floral water that leaves the still with the essential oil. Put back through the still, it gives up a little more oil: cohobation."),
    "wax-o-absolute": ("Jasmine absolute", "The scent of the enfleurage pomade, washed out with alcohol. The most precious of fragrances."),
    "wax-o-fragrance-oil": ("Fragrance oil", "A fragrance ready for wax. Stirred into hot wax, between 80 and 90 °C, at about 10 %: above 10 to 12 %, the fragrance sweats out in droplets on the surface."),
    "wax-o-scented-soy-wax": ("Scented soy wax", "Scented at 85 °C, it pours between 55 and 65 °C, after the cooler."),
}
RECIPES_FR = {
    "wax-o-gin-cotton": "Égrenage du coton", "wax-o-distil-lavender": "Distillation de la lavande",
    "wax-o-cohobation": "Cohobation", "wax-o-enfleurage": "Enfleurage du jasmin",
    "wax-o-lavender-fragrance-oil": "Huile parfumée à la lavande", "wax-o-jasmine-fragrance-oil": "Huile parfumée au jasmin",
    "wax-o-jasmine-absolute": "Lavage de la pommade à l'alcool",
    "wax-o-melt-soy-wax-hot": "Fonte de la cire de soja à 85 °C", "wax-o-scent-soy-wax": "Parfumage de la cire de soja",
    "wax-o-cool-scented-soy-wax": "Refroidissement de la cire parfumée",
    "wax-o-soy-jar-candle-calibrated": "Bougie de soja en pot (mèche calibrée)",
    "wax-o-rapeseed-pillar-candle-calibrated": "Bougie pilier de colza (mèche calibrée)",
    "wax-o-recycle-second-choice": "Recyclage des bougies de second choix", "wax-o-recycle-scraps": "Recyclage des chutes",
    "wax-o-melt-recovered-wax": "Fonte de la cire récupérée", "wax-o-dipped-beeswax-taper": "Chandelle trempée en cire d'abeille",
    "wax-o-cure-crackling-candle": "Cure de la bougie crépitante",
}
RECIPES_EN = {
    "wax-o-gin-cotton": "Ginning cotton", "wax-o-distil-lavender": "Distilling lavender",
    "wax-o-cohobation": "Cohobation", "wax-o-enfleurage": "Jasmine enfleurage",
    "wax-o-lavender-fragrance-oil": "Lavender fragrance oil", "wax-o-jasmine-fragrance-oil": "Jasmine fragrance oil",
    "wax-o-jasmine-absolute": "Washing the pomade with alcohol",
    "wax-o-melt-soy-wax-hot": "Melting soy wax at 85 °C", "wax-o-scent-soy-wax": "Scenting soy wax",
    "wax-o-cool-scented-soy-wax": "Cooling scented wax",
    "wax-o-soy-jar-candle-calibrated": "Soy jar candle (calibrated wick)",
    "wax-o-rapeseed-pillar-candle-calibrated": "Rapeseed pillar candle (calibrated wick)",
    "wax-o-recycle-second-choice": "Recycling second-choice candles", "wax-o-recycle-scraps": "Recycling scraps",
    "wax-o-melt-recovered-wax": "Melting recovered wax", "wax-o-dipped-beeswax-taper": "Dipped beeswax taper",
    "wax-o-cure-crackling-candle": "Curing the crackling candle",
}
TECH_FR = {
    "wax-o-wicks": ("Mèches", "Égrener, filer et tresser le coton ; pré-cirer et sertir des mèches calibrées en trois tailles ; tremper des chandelles."),
    "wax-o-fragrance": ("Parfums", "Distiller la lavande, capter le jasmin par enfleurage, parfumer la cire à chaud et la refroidir jusqu'à sa température de coulée."),
    "wax-o-colours": ("Couleurs", "Garance, indigo, ocre et vert-de-gris : des copeaux colorants pour la cire."),
    "wax-o-curing": ("Cure", "Couler des bougies parfumées et colorées. Une bougie fraîche doit curer : à l'air, ou plus vite à l'étuve."),
    "wax-o-recycling": ("Recyclage de la cire", "Rien ne se perd : les bougies de second choix et les chutes redeviennent de la cire."),
    "wax-o-workshop-science": ("Science de l'atelier", "Le pack de science Atelier : une bougie parfaite."),
}
TECH_EN = {
    "wax-o-wicks": ("Wicks", "Gin, spin and braid cotton; pre-wax and tab calibrated wicks in three sizes; dip tapers."),
    "wax-o-fragrance": ("Fragrance", "Distil lavender, capture jasmine by enfleurage, scent wax while hot and cool it to its pouring temperature."),
    "wax-o-colours": ("Colours", "Madder, indigo, ochre and verdigris: dye chips for wax."),
    "wax-o-curing": ("Curing", "Pour scented, coloured candles. A fresh candle has to cure: in the open air, or faster in a curing cabinet."),
    "wax-o-recycling": ("Wax recycling", "Nothing is lost: second-choice candles and scraps become wax again."),
    "wax-o-workshop-science": ("Workshop science", "The Workshop science pack: a perfect candle."),
}


def build(machines, plants, items, fluids, recipes, techs, colours, lang):
    fr = lang == "fr"
    out = {"entity-name": {}, "entity-description": {}, "item-name": {}, "item-description": {},
           "fluid-name": {}, "fluid-description": {}, "recipe-name": {}, "technology-name": {}, "technology-description": {}}
    for name, (title, desc) in list(machines.items()) + list(plants.items()):
        out["entity-name"][name] = title
        out["entity-description"][name] = desc
    for name, (title, desc) in machines.items():
        out["item-name"][name] = title
    for name, (title, desc) in items.items():
        out["item-name"][name] = title
        if desc:
            out["item-description"][name] = desc
    for colour, label in colours.items():
        out["item-name"]["wax-o-dye-chips-" + colour] = ("Copeaux colorants " if fr else "Dye chips, ") + label
        out["item-name"]["wax-o-fresh-candle-" + colour] = (f"Bougie parfumée fraîche, {label}" if fr else f"Fresh scented candle, {label}")
        out["item-description"]["wax-o-fresh-candle-" + colour] = (
            "Tout juste coulée : la cire doit encore cristalliser et le parfum se fixer. Elle cure seule en quelques minutes, ou plus vite à l'étuve. Le vrai soja demande une à deux semaines."
            if fr else "Just poured: the wax still has to crystallise and the fragrance to settle. It cures by itself in a few minutes, or faster in a curing cabinet. Real soy wax needs one to two weeks.")
        out["item-name"]["wax-o-scented-jar-candle-" + colour] = (f"Bougie parfumée, {label}" if fr else f"Scented jar candle, {label}")
        out["item-description"]["wax-o-scented-jar-candle-" + colour] = (
            "Cire de soja parfumée, colorée, mèche calibrée, curée : prête à brûler." if fr
            else "Scented, coloured soy wax, calibrated wick, cured: ready to burn.")
        out["recipe-name"]["wax-o-cure-" + colour] = (f"Cure à l'étuve, {label}" if fr else f"Cabinet curing, {label}")
        out["recipe-name"]["wax-o-workshop-pack-" + colour] = (f"Pack Atelier ({label})" if fr else f"Workshop pack ({label})")
    for name, (title, desc) in fluids.items():
        out["fluid-name"][name] = title
        out["fluid-description"][name] = desc
    out["recipe-name"].update(recipes)
    for name, (title, desc) in techs.items():
        out["technology-name"][name] = title
        out["technology-description"][name] = desc
    return out


if __name__ == "__main__":
    merge("fr", "workshop.cfg", build(MACHINES_FR, PLANTS_FR, ITEMS_FR, FLUIDS_FR, RECIPES_FR, TECH_FR, COLOURS_FR, "fr"))
    merge("en", "workshop.cfg", build(MACHINES_EN, PLANTS_EN, ITEMS_EN, FLUIDS_EN, RECIPES_EN, TECH_EN, COLOURS_EN, "en"))
    print("workshop locale written")
