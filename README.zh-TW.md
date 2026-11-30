<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/logo-dark-1200.png">
    <img src="assets/brand/logo-1200.png" alt="Refinish" width="440">
  </picture>
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <strong>繁體中文</strong> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a>
</p>

<p align="center">
  <a href="https://github.com/owoevan-dev/refinish-skill/actions/workflows/tests.yml"><img src="https://github.com/owoevan-dev/refinish-skill/actions/workflows/tests.yml/badge.svg" alt="測試"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-1f1c1a" alt="授權：MIT"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-1f1c1a" alt="Python 3.10 以上">
</p>

<p align="center"><strong>不重新生成，只重新完稿。</strong></p>

Refinish 是一個 [Agent Skill](https://agentskills.io)，替手邊已有的圖重新完稿。畫的本身（線稿、姿勢、臉、服裝）保持不動，重畫的是完稿：陰影的形狀、線條的墨色、配色和媒材。內建 37 種完稿方式，從電視動畫賽璐璐、水彩，到浮世繪木版、漫畫網點和像素圖。也能讓 AI 生成的素材擺脫常見的 AI 味。

全部用 Python（NumPy 與 OpenCV）處理，不經過任何影像生成模型，所以出來的角色，就是放進去的那個角色。

<p align="center">
  <img src="docs/images/hero.jpg" alt="同一個角色的六個版本：原圖、水彩、浮世繪木版、漫畫網點、彩繪玻璃、像素圖">
</p>

## 為什麼不直接重新生成？

請影像模型用新畫風重畫一個角色，得到的會是有點不一樣的角色：臉變了一點，手重畫過，服裝細節也跟著跑掉。單張插圖也許無所謂，但一整組必須對得上的立繪就不行。

重新完稿反過來做：畫固定不動，只換完稿。整組角色可以共用同一種風格，到了專案後期要換風格，也不必重畫任何一張。

## 降低 AI 感

生成的圖常帶著一眼就認得出的 AI 味：處處一樣精細、噴槍般的漸層、多餘的光澤和雜訊。重新完稿用一種一致、刻意的手工技法取代這些痕跡：賽璐璐的平塗、水彩的暈染、版畫的線條。只想保留原本的樣子、清掉這些痕跡的話，就用去 AI 味（輕、重）完稿。

完稿改的是上色，不是畫面本身。構圖、細節密度和光線帶來的 AI 感，要在生成時就避免（見 [source-spec.md](skills/refinish/references/source-spec.md)）。它也不會隱藏圖片的來源：生成的圖經過完稿仍然是生成的，平台要求揭露的，照樣要揭露。

## 改什麼、不改什麼

| | |
|---|---|
| **會改** | 線條的粗細、顏色與質感；陰影的形狀與階數；高光；配色與光線，包括夜晚與夕陽；媒材（顏料、紙、墨、網點、像素） |
| **不改** | 比例、眼睛的畫法、姿勢、衣褶、構圖 |

第二列是刻意的。如果你想要的是「照另一位畫師的方式畫臉」，這不是那種工具；如果你想讓自己的圖，用動畫上色部門、版畫工房或像素畫師的方式完稿，那就是。

## 完稿方式

<p align="center">
  <img src="docs/images/styles.jpg" alt="範例角色的 34 種完稿，依類別排列：動畫賽璐璐、乾淨的完稿、雙色印刷、繪畫、版畫與線稿、像素、特殊技法">
</p>

| 類別 | 完稿方式 |
|---|---|
| 動畫賽璐璐 | 電視動畫、濃厚、粗墨線、電影日常、電影夜景、粉彩電影、90 年代、電視夜景、電視夕陽 |
| 乾淨的完稿 | 去 AI 味（輕、重）：保留原圖的顏色與線條，去掉渲染雜訊與噴槍漸層 |
| 雙色與少色印刷 | 原圖自己的兩色、深藍雙色、雙色印刷、棕褐、藍曬、Riso 孔版 |
| 繪畫 | 水彩、不透明水彩、厚塗 |
| 版畫與線稿 | 漫畫網點、動畫原畫、絹印 |
| 特殊技法 | 水墨、浮世繪木版、普普藝術網點、霓虹燈、彩繪玻璃、剪紙、炭筆、粉彩、貼紙 |
| 像素 | 96 px 角色、192 px 頭像 |
| 風景 | 木版、水墨、水彩風景 |

每種完稿在 [presets.md](skills/refinish/references/presets.md) 都有說明：需要什麼、原圖怎麼準備最好、做不到的地方。

## 背景與場景

背景的處理方式不同。手繪背景線條少，大多是長漸層（天空、霧氣、慢慢暗下去的室內），平塗的賽璐璐色階會把這些漸層切成一塊一塊。動畫本來也不用賽璐璐塗背景：賽璐璐是角色，疊在手繪的背景上。

所以背景用乾淨的去 AI 味完稿或風景完稿，角色用賽璐璐完稿疊在上面。`composite.py` 負責把兩者合起來，加上景深、光線包覆，以及讓兩者落在同一種光線裡的調色。

畫在場景裡的角色，可以先用 `cutout.py` 摳出來：畫一圈大概的外框，精確的邊緣交給顏色判斷，同時拿回補好角色位置的背景，可以另外完稿。

## 換顏色，不換畫

這個外掛還有第二個技能 [Recolor](skills/recolor/SKILL.md)：圖保持原樣，只換顏色。直接說要什麼顏色，或給它一張色卡都可以：按部位（「銀色頭髮、黑色外套」）、按種類（所有頭髮、所有金屬），或是給服裝一組主色、副色、點綴色。沒指定的陰影和高光，會照動畫色彩設計的習慣推出來：多數材質的陰影偏冷，皮膚偏暖。

<p align="center">
  <img src="docs/images/recolor.jpg" alt="同一個角色四次：原圖，接著依色卡換色、換成鮮豔的主色副色點綴色配色，以及深淺對調。她手上的畫筆保持原色。">
</p>

線條會換成新顏色的深色版本，虹膜在臉部範圍內換色，眼睛裡的反光點保持白色。角色手上拿的東西可以標成道具，鮮豔的配色就不會連畫筆一起染。哪一塊換錯了，在上面點一個點就能修。

新顏色是用賽璐璐完稿畫出來的。保留原圖本身的畫法（柔和漸層、光澤）只換顏色，已經在計畫中，但還沒做好。

## 不只是濾鏡

- **以部位為單位，不是以像素。** 主體檔（subject file）標出圖裡每個部位是什麼：皮膚、頭髮、每件衣服。每種材質用它自己的顏色上色，紅色緞帶不會滲進旁邊的皮膚。主體檔會自動起草，再用幾個提示點修正。
- **每張結果都會檢查。** 每次完稿都和原圖比對：部位、顏色、外框、消失的五官細節、被印成別的顏色的皮膚、臉部周圍的方框、深色布料上的斑塊。每個警告都會指出位置和可能的原因。
- **對照參考圖。** `fit_style.py` 量測參考圖的完稿（線條深淺、彩度、平塗程度、邊緣柔和度、顆粒），從賽璐璐系的風格一輪一輪調出相符的版本。參考圖只量測，不複製。設計（比例、眼睛畫法）和場景光線不會帶過來；參考圖若是其他技法，就從最接近的內建風格開始，再用文字微調（`tweak_style.py`）。
- **用文字調整。** `tweak_style.py` 把「陰影柔一點」「再鮮豔一點」「線を太く」這類說法轉成參數步驟，並告訴你哪個量測值應該跟著變。
- **改變時段。** 夜晚與夕陽由白天的顏色在線性光中推算，或套用電影感的夜景調色。
- **混合完稿。** `recipe.py` 依部位疊加完稿：衣服用水彩、臉用賽璐璐，或在水彩上以色彩增值疊一層網點。
- **修復原圖。** `repair.py` 修正去背留下的邊、雜點、線稿斷口、跨過材質邊界的滲色，而且不改畫風。

## 實際表現

下面的數字來自專案自己的測試，用的是程式沒看過的圖（這些圖不在 repo 裡）：開圖前先凍結程式、寫好合格標準；看過的圖之後只用於開發。

- **部位。** 在兩組新角色上，搭配 agent 的提示點，41 張中有 39 張在兩輪內每個部位都正確。
- **重新配色。** 8 個新角色，每個套 3 張色卡。135 個換色部位中，有 134 個和色卡顏色的差距在 3.0（CIEDE2000）以內，沒做任何修補前是 132 個。在眼睛審查表上最多點兩輪之後，每個角色的眼睛都換上了新顏色。這部分靠的是選配的頭部模型：沒裝的話，一雙在眼鏡後面的眼睛會被漏掉，一隻被瀏海蓋住的眼睛會換錯。第一組 8 個角色在殘留舊色、眼睛和線條上沒過；修正是在那一組和第二組上做的，最後用這第三組驗證。
- **淺色頭髮重新配色（0.2.1）。** 另外 8 個新角色，其中 5 個是淺色頭髮，換成深色色卡。沒有任何步驟當掉，也沒有任何完稿在 0.2.0 通過的檢查上變成不通過。5 個淺髮角色中有 4 個的斑塊量測值下降 78% 到 92%；第 5 個在後側陰影處的頭髮仍有淡淡的斑塊，這個量測看不到。有 1 個角色沒達到兩項合格標準，程度和 0.2.0 差不多：她眼睛旁的淺色頭髮被讀成皮膚，深色頭髮在那裡硬生生截斷；另外有一小部分頭髮（0.75%）跟著外套變色。
- **37 種完稿套用在 16 個新角色上**（10 個膚色較深，4 個是柔和的噴槍上色），21 種完稿通過所有量測：
  - 除了夕陽與 90 年代以外的所有賽璐璐完稿；
  - 兩種去 AI 味完稿；
  - 繪畫類完稿；
  - 彩繪玻璃、剪紙與貼紙。

  所有完稿都沒有在深色布料上留下斑塊。
- **還沒做好的地方。** 以下都列在[更新紀錄](CHANGELOG.md)中，尚待修正：
  - 漫畫網點會把較深的膚色印得太淺；
  - 普普藝術仍會在臉周圍留下方框；
  - 浮世繪木版會把小麥色皮膚印淡；
  - 柔和噴槍上色的原圖，在所有平塗類完稿下陰影邊緣都會破碎。
  - 緊貼眼睛的淺色頭髮可能被讀成皮膚，重新配色時會留著原本的顏色；
  - 淺色頭髮換成深色時，後側陰影處可能留下淡淡的斑塊；
  - 從深色頭髮換成淺色時，下巴下方的深色陰影可能變成一塊灰色。
- **與真品比對。** 木版、水彩、水墨完稿與博物館的公有領域掃描圖比對過紙色、最深墨色、平塗面積與邊緣加深。
- **對照參考圖**（開發中的測試，不是凍結程式的正式評測）。封閉測試中（參考圖用一個內建風格畫成，再從另一個風格、在另一個角色上擬合），三輪後 8 個完稿數字有 6 個在 10% 內。拿電視動畫的截圖當參考時是 8 個中 4 到 5 個：畫面後製加上的柔焦，賽璐璐完稿做不到。

## 安裝

**Claude Code**

```
/plugin marketplace add owoevan-dev/refinish-skill
/plugin install refinish-skill@refinish-skill
```

**其他 agent**

把 `skills/refinish` 和 `skills/recolor` 一起複製或連結到 agent 的 skills 資料夾，兩個放在同一層（Recolor 會用 `../refinish/scripts` 裡的腳本），或使用 [skills.sh](https://skills.sh)：

```
npx skills add owoevan-dev/refinish-skill
```

腳本需要 Python 3.10 以上，以及 `numpy`、`opencv-python`、`scipy`（`Pillow` 可選）。`skills/refinish/scripts/check_env.py` 會檢查這些套件，並列出安裝已測試版本的指令。不需要 GPU、網路，也不用下載模型。只有一個步驟可選：兩個分割模型 See-Through 與 SAM 2（皆為 Apache-2.0，另外安裝，最好有 NVIDIA 顯示卡）能讀出角色的頭部，並把眼睛分成虹膜、眼白和睫毛（[seethrough.md](skills/refinish/references/seethrough.md)）。它們只標記像素，不畫任何東西。

CI 會測試每次變更：Linux 上用 Python 3.10 到 3.14，Windows 與 macOS 上用 Python 3.13，並在 Linux 上測支援的 OpenCV 範圍兩端（4.12 與 5.1）。三種系統都測過從固定版本全新安裝，macOS 則是 Apple 晶片（macOS 26）與 Intel（macOS 15）。固定版本用的是 OpenCV 5.0.0.93，因為 5.1 的 macOS 版本需要 macOS 15。較舊的 macOS 沒有測試，選配的頭部模型也沒有。

## 使用方式

裝好 skill 後，直接用平常的話請 agent 處理：

> 把 `sprites/` 裡的圖都改成電視動畫賽璐璐，每張風格要一致。

> 這張立繪 AI 味太重，幫我清乾淨，但顏色保持原樣。

> 把 `street.png` 裡的女孩摳出來，改成 90 年代賽璐璐，再放回原位。

> 照 `refs/` 裡那幾張截圖的完稿，套到我的角色上：線條、配色、陰影都要像。也告訴我哪些帶不過來。

> 幫她換成銀髮、紅眼、黑外套，做成電視動畫賽璐璐風格。

agent 會照 [SKILL.md](skills/refinish/SKILL.md) 的流程：先檢查原圖、建立主體檔、套用完稿，自己看過結果才交給你。腳本也可以單獨使用：

```bash
python skills/refinish/scripts/check_input.py source.png
python skills/refinish/scripts/prep.py source.png image.png --scale 2
python skills/refinish/scripts/auto_parts.py image.png subject.json --upscaled 2
python skills/refinish/scripts/refinish.py subject.json tv-cel out.png
```

## 限制

- 不改設計。比例、臉、姿勢與衣褶都來自原圖。
- 部位由程式自動拆分，草稿常有某處拆錯：閉眼或眨眼時漏掉眼睛、把蓋在衣服上的一縷頭髮當成衣服。成品裡出現另一種材質的顏色（那縷頭髮被塗成衣服色），幾乎都是這類拆錯造成的，部位修正後就會恢復。看到時直接用一句話說哪裡錯，例如「這縷是頭髮」，不需要給框或座標，agent 會自己轉成提示點再重跑。乾淨的賽璐璐圖在兩輪提示點內大多會正確；半寫實、密集花紋、黑上黑這類比較難。還是拆不好時，就合併部位、只完稿拆對的部分，或改用不需要部位的完稿（[subject-file.md](skills/refinish/references/subject-file.md)）。
- 柔和的噴槍上色讓平塗類的賽璐璐完稿較難處理，繪畫類完稿比較能應付。同一種材質內的斑塊來自這種上色，不是部位的問題。[source-spec.md](skills/refinish/references/source-spec.md) 說明怎麼請影像模型畫出容易完稿的圖。
- 去背是硬邊。面紗、鏡片、煙霧，不是整塊算角色，就是整塊算背景。
- 重新配色是用賽璐璐完稿重畫，柔和、有光澤的原畫法會被取代，而不是保留。很密的深色線稿（例如黑色的細編辮）會比色卡顏色深，因為線條保留了原本的墨色。
- 不會隱藏圖片的來源。AI 生成的圖經過任何完稿（包括去 AI 味）都仍然是 AI 生成的，這些完稿也沒有針對任何偵測工具調整。

## 文件

| | |
|---|---|
| [SKILL.md](skills/refinish/SKILL.md) | agent 依循的流程，以及每支腳本 |
| [presets.md](skills/refinish/references/presets.md) | 全部 37 種完稿：各自需要什麼、怎麼準備、有哪些限制 |
| [subject-file.md](skills/refinish/references/subject-file.md) | 部位、提示點，以及實測到的失敗情況 |
| [adjusting.md](skills/refinish/references/adjusting.md) | 看起來不對時該改什麼 |
| [cutout.md](skills/refinish/references/cutout.md) | 從場景摳出角色，再放回原位 |
| [compositing.md](skills/refinish/references/compositing.md) | 背景、景深與光線包覆 |
| [style-format.md](skills/refinish/references/style-format.md) | 撰寫或修改風格檔 |
| [legal-and-disclosure.md](skills/refinish/references/legal-and-disclosure.md) | 畫風與著作權，以及 Steam 和 pixiv 的要求 |
| [Recolor 的 SKILL.md](skills/recolor/SKILL.md) | 依色卡替角色換色 |
| [palette-format.md](skills/recolor/references/palette-format.md) | 色卡格式：條目、比對方式、推導出的陰影 |
| [palette-design.md](skills/recolor/references/palette-design.md) | 怎麼挑色卡的顏色，以及這些規則的出處 |
| [seethrough.md](skills/refinish/references/seethrough.md) | 用兩個分割模型讀出頭部與眼睛（可選） |

文件本身以英文撰寫。

## 參與貢獻

歡迎用 [Issues](https://github.com/owoevan-dev/refinish-skill/issues) 回報問題或許願新的完稿方式。目前不接受外部的 pull request，原因與替代做法寫在 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 授權

[MIT](LICENSE)。上方圖片中的範例角色都是用影像模型生成的；圖中所有完稿和換色都是這個 skill 的輸出。skill 的 `evals` 資料夾裡的測試圖是程式畫的；標誌的字是 Noto Serif TC（SIL Open Font License）轉成的外框。
