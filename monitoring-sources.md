# AI 監控源清單（Monitoring Sources）

> 目標：建立前沿 AI 情報流水線第一層。公司一按發布，RSS 幾秒內到達，快於任何媒體。

## 一、官方部落格（RSS，立刻性）

- OpenAI Blog: https://openai.com/blog/rss.xml
- Anthropic News: https://www.anthropic.com/news/rss.xml
- Google DeepMind Blog: https://deepmind.google/discover/rss.xml
- Meta AI Blog: https://ai.meta.com/blog/rss/
- Microsoft AI Blog: https://blogs.microsoft.com/ai/feed/
- NVIDIA AI Blog: https://blogs.nvidia.com/ai/feed/
- Hugging Face Blog: https://huggingface.co/blog/feed.xml
- Mistral AI Blog: https://mistral.ai/news/rss.xml

## 二、X 關鍵字搜尋（工程師第一時間）

- OpenAI
- Anthropic
- ChatGPT
- Claude
- Gemini
- LLM
- AI agent
- model release
- AI safety
- recursive self-improvement

## 三、技術討論與資訊站

- Hacker News: https://news.ycombinator.com/rss
- arXiv cs.AI: https://arxiv.org/rss/cs.AI
- arXiv cs.LG: https://arxiv.org/rss/cs.LG
- The Verge AI: https://www.theverge.com/rss/ai/index.xml
- Ars Technica AI: https://feeds.arstechnica.com/arstechnica/ai
- TechCrunch AI: https://techcrunch.com/category/artificial-intelligence/feed/
- Axios AI: https://www.axios.com/feeds/ai.xml

## 四、GitHub 趋势

- GitHub Trending: https://github.com/trending
- GitHub AI Releases: https://github.com/topics/ai

## 五、過濾規則（LLM 用）

1. 只保留 48 小時內的新聞
2. 掉掉重複事件（同一事情只留權威最高的一則）
3. 優先級：官方公告 > 研究論文 > 媒體報導 > 社群討論
4. 關鍵字味道分：模型發布、安全、調整、agent、價格變動

## 六、排程建議

- 每天上午 8 點掃一遍（台灣時間）
- 每個來源記錄：時間、標題、一句語摘要、原始連結
- 輸出格式：JSON，供第二層過濾直接讀取
