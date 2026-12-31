# 雷達：疫情雷達＋戰情雷達

每天排定 5 次，但 GitHub 免費排程常延遲或略過，實際約 2 到 3 次；GitHub Actions 自動讀取並搜尋 11 種語言的來源，分類、整合後更新網站。不需要伺服器或 API 金鑰。

網站：https://cxrfile39-cell.github.io/radar/

## 首次啟用

到 repo 的 **Settings → Pages**，把 **Source** 設為 **GitHub Actions**。之後到 **Actions → 每日更新與發布 → Run workflow** 可隨時手動更新。

## 修改

| 想改什麼 | 檔案 |
|---|---|
| 新增或移除來源、搜尋語言 | `config/sources.json` |
| 疾病與戰情議題的各語言關鍵字 | `config/topics.json` |
| 國營媒體名單與所屬國家 | `config/state_media.json` |
| 國家名稱與別名 | `config/countries.json` |
| 更新時間（UTC） | `.github/workflows/update.yml` 的 `cron` |

## 運作方式

- `scripts/update.py` 讀取 RSS、疾管署開放資料、WHO API，並掃描 GDELT 過去 24 小時的多語新聞索引。
- RSS 會遵守網站的 robots.txt；疾管署開放資料、WHO 與 GDELT 是公開提供程式介接的介面。
- 只保存標題、連結、來源、時間與自行產生的摘要，不保存內文。消息最多保留 14 天；每個雷達上限 1500 則，超過時先捨棄最舊的搜尋結果。
- 中英文以外的疫情新聞、戰情「今日焦點」會有一句 AI 英文摘要，由 Qwen3-8B 在 GitHub Actions 上產生（`scripts/summarize.py`），只根據標題與網頁導言，不用金鑰。其他戰情新聞只留原文。網站更新後才開始跑；數字、病名、國家與原文對不上的摘要不顯示。
- 國家與主題標籤靠關鍵字判斷，會有誤判與遺漏。
- 發布時會替程式檔加上版本號（`scripts/build_site.py`），開啟或切回時發現新版就自動換上。
- 從背景切回網頁或 App 時會自動檢查新資料；一直開著時每 15 分鐘檢查一次。
- 瀏覽人次用 GoatCounter（cxrfile2），「雷達總計」是三個頁面的合計，不含同帳號的其他網站。
- 單一來源失敗時其他來源照常更新，並在網頁「來源狀態」列出原因。

## 資料限制

「今日焦點」與戰情地圖反映報導量，不代表疫情嚴重度或戰況強度。本站不是醫療或安全建議，請以各主管機關的現行公告為準。

疾管署資料依「政府資料開放授權條款第 1 版」使用；各新聞標題的權利屬原媒體。
