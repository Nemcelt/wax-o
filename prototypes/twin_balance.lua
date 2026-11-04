-- Balance between the twin planets (docs/MAGNETA.md, "Difficulté asymétrique").
-- Costs stay the same on both planets. Magneta's extra difficulty is in the
-- trade: it sends Waxo more kinds of parts than it receives (see exchange.lua).
return {
  -- Waxo's local versions of Magneta's parts (honey house without motors...):
  -- ingredients multiplied by this, for a partner who is behind.
  waxo_fallback = 4,
}
