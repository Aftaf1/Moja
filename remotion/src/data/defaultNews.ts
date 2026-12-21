import { NewsData } from "../types";

export const DEFAULT_NEWS_DATA: NewsData = {
  generatedAt: "2026-12-21T00:00:00Z",
  lead: {
    headline: "Open-Source AI Agents Hit Major Free Milestone",
    summary:
      "Builders now have a free open-source stack that rivals $20/mo tools. Setup takes minutes with local models, automation hooks, and live GitHub templates.",
    sourceName: "TechCrunch AI",
    sourceDomain: "techcrunch.com",
    url: "https://techcrunch.com/category/artificial-intelligence/",
    publishedAt: "2026-12-21T00:00:00Z",
    points: 412,
    comments: 138,
    stars: 14200,
    metrics: [
      { label: "GITHUB STARS", value: "14.2K", tone: "emerald" },
      { label: "HN POINTS", value: "412", tone: "blue" },
      { label: "COST", value: "FREE", tone: "emerald" },
    ],
    comparison: {
      title: "COST VS ALTERNATIVES",
      leftLabel: "TYPICAL PAID",
      leftValue: "$20/mo",
      rightLabel: "THIS RELEASE",
      rightValue: "FREE",
      badge: "$0 • FREE",
      footnote: "Open / free access highlighted in today's report",
    },
    badges: ["$0 • FREE", "STEP 1/4", "TECHCRUNCH AI"],
    steps: [
      { num: 1, label: "PICK MODEL", desc: "Grab open weights", heightPct: 34 },
      { num: 2, label: "CONNECT API", desc: "Wire live data", heightPct: 56 },
      { num: 3, label: "AUTOMATE", desc: "Schedule daily runs", heightPct: 78 },
      { num: 4, label: "PUBLISH", desc: "Ship crisp Shorts", heightPct: 96 },
    ],
    captions: [
      {
        start: 0.5,
        end: 4.4,
        text: "Free open-source AI agents are here",
        highlight: "Free",
      },
      {
        start: 5.0,
        end: 8.8,
        text: "Trending across TechCrunch and HN",
        highlight: "Trending",
      },
      {
        start: 9.5,
        end: 13.6,
        text: "Skip the $20/mo subscription wall",
        highlight: "$20/mo",
      },
      {
        start: 14.3,
        end: 18.6,
        text: "Here is how it works in 4 steps",
        highlight: "4",
      },
      {
        start: 19.3,
        end: 23.0,
        text: "Over 14.2K developers starred it",
        highlight: "14.2K",
      },
      {
        start: 23.5,
        end: 25.7,
        text: "Follow for daily AI breakdowns",
        highlight: "daily",
      },
    ],
  },
  relatedStories: [
    {
      headline: "New Benchmark Tracks Real-World Agent Reliability",
      sourceName: "The Verge Tech",
      sourceDomain: "theverge.com",
      url: "https://www.theverge.com/tech",
      metric: "TRENDING",
    },
    {
      headline: "Local Inference Speeds Jump Across Consumer CPUs",
      sourceName: "Hacker News",
      sourceDomain: "news.ycombinator.com",
      url: "https://news.ycombinator.com",
      metric: "328 PTS",
    },
  ],
  video: {
    title: "Free Open-Source AI Agents Just Beat $20/mo Tools #Shorts",
    description: "Today's top AI & tech story breakdown.",
    tags: ["shorts", "ai", "opensource", "technews", "automation"],
    hashtags: ["#Shorts", "#AI", "#TechNews"],
    durationSeconds: 26,
    stageLoopSeconds: 12,
  },
};
