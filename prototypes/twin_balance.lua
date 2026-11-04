-- Balance between the twin planets (docs/MAGNETA.md, "Difficulté asymétrique").
-- The two planets should move at about the same pace, but Magneta carries more
-- of the difficulty: it is meant for the more experienced player. Waxo stays
-- the gentler planet.
return {
  -- Magneta's lab technologies cost this much more than their base count.
  magneta_research = 1.5,
  -- Waxo's local versions of Magneta's parts (honey house without motors...):
  -- ingredients multiplied by this, for a partner who is behind.
  waxo_fallback = 3,
}
