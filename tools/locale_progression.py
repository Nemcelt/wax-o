"""Texts of the first steps (prototypes/progression.lua) and of the Tips & Tricks entry (prototypes/tips.lua)."""
from add_locale import merge

FR = {
    "technology-name": {
        "wax-o-fossil-wax": "Cire fossile",
        "wax-o-rushlights": "Chandelles de jonc",
        "wax-o-first-pour": "Première coulée",
        "wax-o-candle-making": "Le métier de cirier",
    },
    "technology-description": {
        "wax-o-fossil-wax": "L'ozokérite est une cire : elle se fond. Minez-en pour apprendre à la fondre.",
        "wax-o-rushlights": "La moelle des joncs fait une mèche. Récoltez des joncs au bord de l'eau.",
        "wax-o-first-pour": "Un fondoir en place : reste à couler la cire autour d'une mèche.",
        "wax-o-candle-making": "Dix bougies coulées : le métier rentre. Place à l'organisation de l'atelier, et à la science.",
    },
    "tips-and-tricks-item-name": {
        "wax-o": "Wax-O",
        "wax-o-first-candles": "Les premières bougies",
        "wax-o-energy": "Chauffer sans charbon",
        "wax-o-fields-tip": "Les plaines",
        "wax-o-bees-tip": "Les abeilles",
        "wax-o-departure-tip": "Quitter Wax-O",
    },
    "tips-and-tricks-item-description": {
        "wax-o": "Vous démarrez sur [planet=wax-o] [font=default-bold]Wax-O[/font], la planète de la bougie. Ici, tout tourne autour de la cire : on la mine, on la cultive, on la récolte, on la fond et on la coule.\n\nIl n'y a [font=default-bold]ni charbon ni pétrole[/font]. Pour avancer, faites les choses : chaque geste (miner, récolter, construire, couler) [font=default-bold]débloque la suite[/font] dans l'arbre des recherches.",
        "wax-o-first-candles": "Commencez par ce qui est à portée de main : la [item=wax-o-ozokerite] cire fossile dans le sol et les [entity=wax-o-rushes] joncs au bord de l'eau.\n\nUne cire se fond, puis se coule autour d'une mèche. Suivez les recherches qui s'ouvrent : elles vous mènent à votre première bougie.",
        "wax-o-energy": "Le combustible de Wax-O, c'est d'abord la cire elle-même : l'[item=wax-o-ozokerite] ozokérite brûle dans les foyers, les fours et les chaudières.\n\nPlus tard, les champs donneront de la paille, des coques et du tourteau, qui brûlent aussi.",
        "wax-o-fields-tip": "Les [tile=wax-o-fertile-soil] plaines de terre grasse, un peu plus loin, abritent du soja, du colza et des tournesols sauvages. Leurs graines donnent des huiles, et ces huiles deviennent des cires.\n\nRécoltez-en à la main pour commencer : ce sont aussi des semences.",
        "wax-o-bees-tip": "Des ruches sauvages vivent dans les plaines. Une ruche ne travaille bien qu'entourée de [font=default-bold]fleurs[/font], et les fleurs poussent mieux près d'une ruche.\n\nGare aux frelons : ils en veulent aux abeilles.",
        "wax-o-departure-tip": "Ce qui manque à Wax-O se trouve ailleurs : le pétrole, et avec lui la [font=default-bold]paraffine[/font], sont sur Nauvis.\n\nUne navette de cire, construite sur place, vous y emmènera. Elle ne sert qu'une fois : préparez bien ce que vous emportez.",
    },
}

EN = {
    "technology-name": {
        "wax-o-fossil-wax": "Fossil wax",
        "wax-o-rushlights": "Rushlights",
        "wax-o-first-pour": "First pour",
        "wax-o-candle-making": "Candle making",
    },
    "technology-description": {
        "wax-o-fossil-wax": "Ozokerite is a wax: it melts. Mine some to learn how to melt it.",
        "wax-o-rushlights": "Rush pith makes a wick. Gather rushes by the water.",
        "wax-o-first-pour": "A melter is up: now pour the wax around a wick.",
        "wax-o-candle-making": "Ten candles poured: you know the trade. Time to organise the workshop, and for science.",
    },
    "tips-and-tricks-item-name": {
        "wax-o": "Wax-O",
        "wax-o-first-candles": "The first candles",
        "wax-o-energy": "Heat without coal",
        "wax-o-fields-tip": "The plains",
        "wax-o-bees-tip": "The bees",
        "wax-o-departure-tip": "Leaving Wax-O",
    },
    "tips-and-tricks-item-description": {
        "wax-o": "You start on [planet=wax-o] [font=default-bold]Wax-O[/font], the candle planet. Everything here is about wax: mined, grown, gathered, melted and poured.\n\nThere is [font=default-bold]no coal and no oil[/font]. To move on, do things: every action (mining, gathering, building, pouring) [font=default-bold]unlocks what comes next[/font] in the research tree.",
        "wax-o-first-candles": "Start with what is at hand: [item=wax-o-ozokerite] fossil wax in the ground and [entity=wax-o-rushes] rushes by the water.\n\nWax melts, then pours around a wick. Follow the research that opens up: it leads to your first candle.",
        "wax-o-energy": "Wax-O's first fuel is wax itself: [item=wax-o-ozokerite] ozokerite burns in burners, furnaces and boilers.\n\nLater, the fields give straw, hulls and oilcake, which burn too.",
        "wax-o-fields-tip": "The [tile=wax-o-fertile-soil] rich loam plains, a little further away, hold wild soy, rapeseed and sunflowers. Their seeds give oils, and the oils become waxes.\n\nGather some by hand to begin with: they are seeds too.",
        "wax-o-bees-tip": "Wild hives live on the plains. A hive works well only surrounded by [font=default-bold]flowers[/font], and flowers grow better near a hive.\n\nBeware of hornets: they are after the bees.",
        "wax-o-departure-tip": "What Wax-O lacks is elsewhere: oil, and with it [font=default-bold]paraffin[/font], is on Nauvis.\n\nA wax shuttle, built on site, will take you there. It works only once: choose well what you bring.",
    },
}

if __name__ == "__main__":
    merge("fr", "wax-o.cfg", FR)
    merge("en", "wax-o.cfg", EN)
    print("locale merged")
