"""Milestone 2 texts (the fields)."""
from add_locale import merge

FR = {
    "tile-name": {"wax-o-fertile-soil": "Terre grasse"},
    "autoplace-control-names": {"wax-o-wild-crops": "Cultures sauvages"},
    "entity-name": {
        "wax-o-soy-plant": "Soja", "wax-o-rapeseed-plant": "Colza", "wax-o-sunflower-plant": "Tournesol",
        "wax-o-huller": "Décortiqueuse", "wax-o-screw-press": "Presse à vis", "wax-o-oil-refinery": "Raffinerie d'huile",
        "wax-o-electrolyser": "Électrolyseur", "wax-o-hydrogenator": "Hydrogénateur",
        "wax-o-winterisation-tank": "Cuve de winterisation"},
    "entity-description": {
        "wax-o-soy-plant": "Pousse sur la terre grasse des plaines. Ses fèves sont à la fois la récolte et la semence.",
        "wax-o-rapeseed-plant": "Le colza en fleur, d'un jaune vif. Ses graines donnent une huile riche ; ses tiges, de la paille.",
        "wax-o-sunflower-plant": "Le tournesol. Ses graines donnent une huile claire et, par le froid, une cire dure.",
        "wax-o-huller": "Sépare les coques des fèves et des graines.",
        "wax-o-screw-press": "Une grande vis écrase les graines : l'huile coule, le tourteau reste.",
        "wax-o-oil-refinery": "Dégomme l'huile brute à l'eau et la blanchit à la terre décolorante.",
        "wax-o-electrolyser": "Sépare l'eau : l'hydrogène est gardé, l'oxygène part dans l'air.",
        "wax-o-hydrogenator": "Fait réagir l'huile et l'hydrogène sur un catalyseur : l'huile liquide devient une cire solide. C'est ainsi que naissent les cires de soja et de colza.",
        "wax-o-winterisation-tank": "Refroidit lentement l'huile de tournesol : ses cires cristallisent et se séparent. C'est la vraie origine de la cire de tournesol."},
    "item-name": {
        "wax-o-soybean": "Fèves de soja", "wax-o-rapeseed": "Graines de colza", "wax-o-sunflower-seed": "Graines de tournesol",
        "wax-o-dehulled-soybean": "Fèves décortiquées", "wax-o-sunflower-kernel": "Amandes de tournesol", "wax-o-straw": "Paille",
        "wax-o-hulls": "Coques", "wax-o-oilcake": "Tourteau", "wax-o-bleaching-earth": "Terre décolorante",
        "wax-o-copper-catalyst": "Catalyseur au cuivre", "wax-o-stoneware-pot": "Pot en grès", "wax-o-soy-wax": "Cire de soja",
        "wax-o-rapeseed-wax": "Cire de colza", "wax-o-sunflower-wax": "Cire de tournesol",
        "wax-o-soy-jar-candle": "Bougie de soja en pot", "wax-o-rapeseed-pillar-candle": "Bougie pilier de colza",
        "wax-o-massage-candle": "Bougie de massage",
        "wax-o-huller": "Décortiqueuse", "wax-o-screw-press": "Presse à vis", "wax-o-oil-refinery": "Raffinerie d'huile",
        "wax-o-electrolyser": "Électrolyseur", "wax-o-hydrogenator": "Hydrogénateur",
        "wax-o-winterisation-tank": "Cuve de winterisation"},
    "item-description": {
        "wax-o-soybean": "La récolte du soja, et sa semence.",
        "wax-o-rapeseed": "Petites graines noires, riches en huile. Se sèment aussi.",
        "wax-o-sunflower-seed": "Graines striées. Se sèment, ou se décortiquent pour l'huile.",
        "wax-o-straw": "Tiges sèches de colza et de tournesol. Combustible.",
        "wax-o-hulls": "Coques des fèves et des graines. Combustible.",
        "wax-o-oilcake": "Ce qui reste des graines après le pressage. Combustible, et engrais plus tard.",
        "wax-o-bleaching-earth": "Une argile activée qui retient les pigments et les impuretés de l'huile.",
        "wax-o-copper-catalyst": "Chromite de cuivre sur argile : rend l'hydrogénation possible. Se récupère presque toujours.",
        "wax-o-stoneware-pot": "Un pot en grès cuit, pour les bougies en contenant.",
        "wax-o-soy-wax": "Flocons de cire de soja : une cire douce, qui fond bas et brûle lentement. Idéale en contenant.",
        "wax-o-rapeseed-wax": "Flocons de cire de colza : un peu plus ferme que le soja.",
        "wax-o-sunflower-wax": "Cristaux de cire de tournesol, très durs. En petite dose, ils durcissent les cires molles.",
        "wax-o-soy-jar-candle": "Cire de soja coulée en pot de grès. Se coule entre 55 et 80 °C.",
        "wax-o-rapeseed-pillar-candle": "Un pilier de colza durci au tournesol : il tient debout sans contenant.",
        "wax-o-massage-candle": "Soja et huile de tournesol : sa cire fondue, tiède, se verse sur la peau."},
    "fluid-name": {
        "wax-o-crude-soy-oil": "Huile de soja brute", "wax-o-crude-rapeseed-oil": "Huile de colza brute",
        "wax-o-crude-sunflower-oil": "Huile de tournesol brute", "wax-o-soy-oil": "Huile de soja raffinée",
        "wax-o-rapeseed-oil": "Huile de colza raffinée", "wax-o-sunflower-oil": "Huile de tournesol",
        "wax-o-hydrogen": "Hydrogène", "wax-o-molten-soy-wax": "Cire de soja fondue",
        "wax-o-molten-rapeseed-wax": "Cire de colza fondue"},
    "fluid-description": {
        "wax-o-molten-soy-wax": "Sort du fondoir à 65 °C. Se coule entre 55 et 80 °C.",
        "wax-o-molten-rapeseed-wax": "Sort du fondoir à 70 °C. Se coule entre 60 et 85 °C."},
    "recipe-name": {
        "wax-o-agricultural-tower": "Tour agricole (tourteau)", "wax-o-dehull-soybean": "Décorticage du soja",
        "wax-o-dehull-sunflower": "Décorticage du tournesol", "wax-o-press-soybean": "Pressage du soja",
        "wax-o-press-rapeseed": "Pressage du colza", "wax-o-press-sunflower": "Pressage du tournesol",
        "wax-o-refine-soy-oil": "Raffinage de l'huile de soja", "wax-o-refine-rapeseed-oil": "Raffinage de l'huile de colza",
        "wax-o-winterise-sunflower-oil": "Winterisation de l'huile de tournesol", "wax-o-electrolysis": "Électrolyse de l'eau",
        "wax-o-hydrogenate-soy-oil": "Hydrogénation de l'huile de soja",
        "wax-o-hydrogenate-rapeseed-oil": "Hydrogénation de l'huile de colza",
        "wax-o-melt-soy-wax": "Fonte de la cire de soja", "wax-o-melt-rapeseed-wax": "Fonte de la cire de colza"},
    "technology-name": {"wax-o-fields": "Champs de Wax-O", "wax-o-oil-refining": "Raffinage des huiles",
                        "wax-o-hydrogenation": "Hydrogénation"},
    "technology-description": {
        "wax-o-fields": "Semer le soja, le colza et le tournesol, décortiquer et presser les graines.",
        "wax-o-oil-refining": "Dégommer et blanchir les huiles brutes ; séparer la cire de tournesol par le froid.",
        "wax-o-hydrogenation": "Transformer les huiles en cires de soja et de colza, et couler les premières bougies végétales."},
}

EN = {
    "tile-name": {"wax-o-fertile-soil": "Rich loam"},
    "autoplace-control-names": {"wax-o-wild-crops": "Wild crops"},
    "entity-name": {
        "wax-o-soy-plant": "Soy", "wax-o-rapeseed-plant": "Rapeseed", "wax-o-sunflower-plant": "Sunflower",
        "wax-o-huller": "Huller", "wax-o-screw-press": "Screw press", "wax-o-oil-refinery": "Oil refinery",
        "wax-o-electrolyser": "Electrolyser", "wax-o-hydrogenator": "Hydrogenator",
        "wax-o-winterisation-tank": "Winterisation tank"},
    "entity-description": {
        "wax-o-soy-plant": "Grows on the rich loam of the plains. Its beans are both the harvest and the seed.",
        "wax-o-rapeseed-plant": "Bright yellow rapeseed in flower. Its seeds give a rich oil; its stems, straw.",
        "wax-o-sunflower-plant": "Sunflowers. Their seeds give a clear oil and, through cold, a hard wax.",
        "wax-o-huller": "Separates the hulls from beans and seeds.",
        "wax-o-screw-press": "A large screw crushes the seeds: the oil flows, the oilcake stays.",
        "wax-o-oil-refinery": "Degums crude oil with water and bleaches it with bleaching earth.",
        "wax-o-electrolyser": "Splits water: the hydrogen is kept, the oxygen goes into the air.",
        "wax-o-hydrogenator": "Reacts oil with hydrogen on a catalyst: liquid oil becomes solid wax. This is how soy and rapeseed waxes are made.",
        "wax-o-winterisation-tank": "Slowly cools sunflower oil: its waxes crystallise and separate. This is where sunflower wax really comes from."},
    "item-name": {
        "wax-o-soybean": "Soybeans", "wax-o-rapeseed": "Rapeseed", "wax-o-sunflower-seed": "Sunflower seeds",
        "wax-o-dehulled-soybean": "Dehulled soybeans", "wax-o-sunflower-kernel": "Sunflower kernels", "wax-o-straw": "Straw",
        "wax-o-hulls": "Hulls", "wax-o-oilcake": "Oilcake", "wax-o-bleaching-earth": "Bleaching earth",
        "wax-o-copper-catalyst": "Copper catalyst", "wax-o-stoneware-pot": "Stoneware pot", "wax-o-soy-wax": "Soy wax",
        "wax-o-rapeseed-wax": "Rapeseed wax", "wax-o-sunflower-wax": "Sunflower wax",
        "wax-o-soy-jar-candle": "Soy jar candle", "wax-o-rapeseed-pillar-candle": "Rapeseed pillar candle",
        "wax-o-massage-candle": "Massage candle",
        "wax-o-huller": "Huller", "wax-o-screw-press": "Screw press", "wax-o-oil-refinery": "Oil refinery",
        "wax-o-electrolyser": "Electrolyser", "wax-o-hydrogenator": "Hydrogenator",
        "wax-o-winterisation-tank": "Winterisation tank"},
    "item-description": {
        "wax-o-soybean": "The soy harvest, and its seed.",
        "wax-o-rapeseed": "Small black seeds, rich in oil. Also sown.",
        "wax-o-sunflower-seed": "Striped seeds. Sown, or hulled for oil.",
        "wax-o-straw": "Dry rapeseed and sunflower stems. Fuel.",
        "wax-o-hulls": "Hulls of beans and seeds. Fuel.",
        "wax-o-oilcake": "What is left of the seeds after pressing. Fuel, and fertiliser later.",
        "wax-o-bleaching-earth": "An activated clay that holds back the oil's pigments and impurities.",
        "wax-o-copper-catalyst": "Copper chromite on clay: makes hydrogenation possible. Almost always recovered.",
        "wax-o-stoneware-pot": "A fired stoneware pot, for container candles.",
        "wax-o-soy-wax": "Soy wax flakes: a soft wax that melts low and burns slowly. Ideal in containers.",
        "wax-o-rapeseed-wax": "Rapeseed wax flakes: a little firmer than soy.",
        "wax-o-sunflower-wax": "Very hard sunflower wax crystals. A little of it hardens soft waxes.",
        "wax-o-soy-jar-candle": "Soy wax poured in a stoneware pot. Pours between 55 and 80 °C.",
        "wax-o-rapeseed-pillar-candle": "A rapeseed pillar hardened with sunflower wax: it stands without a container.",
        "wax-o-massage-candle": "Soy and sunflower oil: its lukewarm melted wax is poured on the skin."},
    "fluid-name": {
        "wax-o-crude-soy-oil": "Crude soy oil", "wax-o-crude-rapeseed-oil": "Crude rapeseed oil",
        "wax-o-crude-sunflower-oil": "Crude sunflower oil", "wax-o-soy-oil": "Refined soy oil",
        "wax-o-rapeseed-oil": "Refined rapeseed oil", "wax-o-sunflower-oil": "Sunflower oil",
        "wax-o-hydrogen": "Hydrogen", "wax-o-molten-soy-wax": "Molten soy wax",
        "wax-o-molten-rapeseed-wax": "Molten rapeseed wax"},
    "fluid-description": {
        "wax-o-molten-soy-wax": "Leaves the melter at 65 °C. Pours between 55 and 80 °C.",
        "wax-o-molten-rapeseed-wax": "Leaves the melter at 70 °C. Pours between 60 and 85 °C."},
    "recipe-name": {
        "wax-o-agricultural-tower": "Agricultural tower (oilcake)", "wax-o-dehull-soybean": "Hulling soybeans",
        "wax-o-dehull-sunflower": "Hulling sunflower seeds", "wax-o-press-soybean": "Pressing soybeans",
        "wax-o-press-rapeseed": "Pressing rapeseed", "wax-o-press-sunflower": "Pressing sunflower kernels",
        "wax-o-refine-soy-oil": "Refining soy oil", "wax-o-refine-rapeseed-oil": "Refining rapeseed oil",
        "wax-o-winterise-sunflower-oil": "Winterising sunflower oil", "wax-o-electrolysis": "Water electrolysis",
        "wax-o-hydrogenate-soy-oil": "Hydrogenating soy oil", "wax-o-hydrogenate-rapeseed-oil": "Hydrogenating rapeseed oil",
        "wax-o-melt-soy-wax": "Melting soy wax", "wax-o-melt-rapeseed-wax": "Melting rapeseed wax"},
    "technology-name": {"wax-o-fields": "Wax-O fields", "wax-o-oil-refining": "Oil refining",
                        "wax-o-hydrogenation": "Hydrogenation"},
    "technology-description": {
        "wax-o-fields": "Sow soy, rapeseed and sunflowers; hull and press the seeds.",
        "wax-o-oil-refining": "Degum and bleach crude oils; separate sunflower wax by cold.",
        "wax-o-hydrogenation": "Turn oils into soy and rapeseed waxes, and pour the first vegetable candles."},
}

if __name__ == "__main__":
    merge("fr", "wax-o.cfg", FR)
    merge("en", "wax-o.cfg", EN)
    print("locale merged")
