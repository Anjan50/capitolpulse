/** Every specialist word on the site, in everyday language. Also given to the AI assistant. */
export const GLOSSARY = {
  signal: ["Signal", "Positive means similar past purchases beat the market more often than a typical stock. Negative means less often. Neutral means the difference is too small to tell apart from luck."],
  score: ["Conviction Score", "A 0 to 100 summary of five things: how many lawmakers bought, how their past trades did, whether they oversee the industry, company growth, and the market. A high score has not been shown to predict gains."],
  market: ["The market", "The S&P 500, an index of about 500 large US companies. Beating it means doing better than simply buying a fund that holds all of them."],
  versus: ["Compared with the market", "The trade's gain minus what the S&P 500 did over the same days. +5% means it did 5 points better than the index."],
  cluster: ["Group buying", "Two or more lawmakers bought the same stock within 30 days of each other."],
  delay: ["Hidden for", "Days between the trade and the public report. The law allows up to 45 days. Until the report appears, nobody outside can know."],
  record: ["Track record", "The average result against the market for someone who bought after each report became public. It is pulled toward zero when there are only a few trades, so one lucky trade does not count for much."],
  fromFiling: ["If you had copied it", "The result for someone who bought on the first trading day after the report became public, and sold when the lawmaker did."],
  worstFall: ["Worst fall", "The biggest drop from a high point to the next low point. It shows how bad things got along the way."],
  likely: ["Likely range", "The yearly gap to the market could reasonably sit anywhere in this range. If the range includes zero, the result may be luck."],
  mood: ["Market mood", "A 0 to 100 average of ten or so economic readings, such as interest rates and market swings. Higher is calmer and stronger."],
  estCost: ["Estimated cost", "Reports give a dollar range, not an exact amount. This uses the middle of the range."],
} as const satisfies Record<string, readonly [string, string]>;
export type Word = keyof typeof GLOSSARY;
