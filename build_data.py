"""Excel(AIエージェントリスト) → site/agents.json 生成スクリプト
日本語版781件のみ対象。タイトルからカテゴリを自動分類し、Artifactsの概要を説明文として付与。
"""
import pandas as pd
import re, json, html, random, math
from pathlib import Path

BASE = Path(__file__).parent
XLSX = BASE / "AIエージェントリスト" / "ai-coe-assetscaling-assets-06092026.xlsx"
OUT = BASE / "site" / "agents.json"
OUT_JS = BASE / "site" / "agents.js"

# ── サービス（プロダクト/ブランド固有名詞）。タイトルにこれらを含めば最優先で「サービス」へ ──
# 短すぎて誤爆する語は避け、社内で確認できたサービス名を列挙。lower比較。
SERVICE_BRANDS = [
    "guild", "effibot", "athena", "haiq", "shine", "shannon intelligence",
    "gensei", "testzilla", "codebuddy", "lumada", "twx-21", "genbi",
    "databricks genie", "contractiq", "compareiq", "compare iq",
    "insightlens", "contactlens", "voicebrief", "pulsereport", "decisionpulse",
    "cardcapture", "smartpropose", "deplas", "gmda", "langflow", "agentic crag",
    "agentic workflow", "graphrag", "tag ai bot", "servicenow", "google cloud",
    "ask athena", "haiq agent", "effibot for",
]

# ── カテゴリ定義（上から順に評価、最初にマッチしたものを採用）──
# 各カテゴリは日本語＋英語キーワードを併記（英語タイトルの取りこぼし対策）。
CATEGORIES = [
    ("service",  "サービス・プロダクト","◆", SERVICE_BRANDS),
    ("dev",      "開発・コード支援", "</>", ["開発","コード","コーディング","プログラム","github","デバッグ","リファクタ","単体テスト","ut","設計書","sql","スクリプト",
                                          "code","coding","developer","commit","pull request","pandas","polars","python documentation","documentation generator","workflow agent","api "]),
    ("test",     "テスト・品質保証", "✓",   ["テスト","試験","点検","整合性","検証","qa","品質","レビュー観点",
                                          "test","validator","quality","capa","不良","工程異常","作業標準"]),
    ("doc",      "資料・文書作成",   "✎",   ["資料","スライド","powerpoint","ppt","バナー","文書","ドキュメント","議事録","メール","作成","生成","制作","要約","翻訳","校正","平易化","草稿","ドラフ","見出し","コピー",
                                          "generator","generate","document","report","summary","minute","proposal","email","draft","rewrite","presentation","slide","copy","writing","creation"]),
    ("analysis", "データ分析・診断", "◴",   ["分析","診断","解析","データ","統計","可視化","予測","異常検知","モニタリング","推定","シミュレ","最適化",
                                          "analysis","analytics","simulation","prediction","forecast","fte","risk alert","model","data "]),
    ("research", "情報収集・調査",   "⌕",   ["収集","調査","検索","リサーチ","情報","動向","pest","市場","ベンチマーク","探索","ニュース","抽出","リストアップ",
                                          "research","news","listening","exploration","search","intelligence","profiling","retrieval","insight","discovery"]),
    ("sales",    "営業・顧客対応",   "♚",   ["営業","提案","顧客","問い合わせ","問合せ","サポート","保守","ヘルプ","cs","コンタクト","クレーム","受付","引き合い","訴求","稟議","与信","融資",
                                          "sales","marketing","crm","customer","contact","lead","rfq","enablement","discount","chatbot","proposal document","reminder"]),
    ("review",   "レビュー・チェック","⚑",  ["レビュー","チェック","ガイドライン","認定","規程","監査","コンプライアンス","リーガル","契約","適合","採点","ルーブリック","重要事項",
                                          "review","checker","compliance","legal","nda","regulatory","assessment","audit","match","contract","validator","license"]),
    ("knowledge","ナレッジ・業務支援","◈",  ["ナレッジ","管理","業務","ヘルプデスク","faq","知識","教育","オンボーディング","継承","タスク","wbs","プロマネ","計画立案","段取り","学習支援","振り返り",
                                          "management","reminder","ojt","onboarding","knowledge","support agent","assistant","scheduling"]),
]
DEFAULT_CAT = ("other", "その他", "✦", [])

def classify(title: str):
    t = title.lower()
    for cid, name, icon, kws in CATEGORIES:
        for kw in kws:
            if kw in t:
                return cid
    return DEFAULT_CAT[0]

def parse_date(s):
    """'2026年6月2日 02:00' → '2026-06-02'"""
    if pd.isna(s):
        return ""
    m = re.match(r"(\d+)年(\d+)月(\d+)日", str(s))
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return ""

def clean_owner(raw):
    """'氏名 / ローマ字 (email - 役割), ...' → 先頭の日本語氏名のみ"""
    if pd.isna(raw):
        return ""
    first = str(raw).split(",")[0]
    name = first.split("/")[0].strip()
    name = re.sub(r"\s+", " ", name)
    return name

# ============================================================
# デモ用モックメタデータ（決定論的・seed=Asset ID）
# 実Excelに無いペルソナ向け情報を、再現可能な擬似値で補完する。
# meta.demo=true でUI側に「デモデータ」を明示する。
# ============================================================
DEMO_FIELDS = ["rating", "ratingCount", "certified", "difficulty", "department",
               "effect", "testimonials", "useCases", "tech", "api", "security", "support"]

CAT_DEPT = {
    "sales": "営業統括本部", "dev": "開発・SE本部", "test": "品質保証部",
    "analysis": "研究開発グループ", "research": "研究開発グループ", "review": "コーポレート本部",
    "knowledge": "情報システム部", "doc": "コーポレート本部", "service": "情報システム部",
}
DEPARTMENTS = ["営業統括本部", "開発・SE本部", "コーポレート本部", "製造・生産本部",
               "品質保証部", "研究開発グループ", "情報システム部", "人事・総務部"]
INTEGRATIONS = ["Microsoft Teams", "ServiceNow", "Slack", "SharePoint", "Salesforce",
                "JIRA", "Power BI", "SAP", "Box", "Confluence", "Outlook"]
MODELS = ["Claude (Anthropic)", "GPT-4 系", "Gemini", "社内LLM基盤", "Azure OpenAI"]
COMPLIANCE = ["社内データ取扱規程 準拠", "ISMS対応", "個人情報の自動マスキング",
              "アクセスログ全取得", "SSO / SAML 認証", "オンプレ閉域構成 可"]
SUPPORT_CH = ["AI-CoE ヘルプデスク", "Teams サポートチャネル", "社内ポータルFAQ", "担当SEによる伴走支援"]

def _effect(rng, cat):
    pct = rng.randint(20, 70)
    base = {
        "sales": f"提案準備時間を平均 {pct}% 削減。商談化率の向上に貢献。",
        "dev": f"実装・レビュー工数を平均 {pct}% 削減。品質の均一化を実現。",
        "doc": f"資料作成時間を平均 {pct}% 削減。フォーマット統一で差戻しを低減。",
        "analysis": f"分析リードタイムを平均 {pct}% 短縮。意思決定を高速化。",
        "research": f"情報収集の所要時間を平均 {pct}% 削減。網羅性も向上。",
        "review": f"チェック工数を平均 {pct}% 削減。指摘の見落としを抑制。",
        "test": f"テスト設計・実行の工数を平均 {pct}% 削減。",
        "knowledge": f"問い合わせ一次対応を平均 {pct}% 自動化。",
        "service": f"運用負荷を平均 {pct}% 軽減。導入から定着までを支援。",
    }
    return base.get(cat, f"対象業務の工数を平均 {pct}% 削減。")

def _testimonials(rng, cat):
    roles = ["営業3年目", "営業マネージャ", "現場SE", "プロジェクトリーダ", "コーポレート担当", "若手スタッフ"]
    lines = [
        "最初の30分で使い方を理解でき、その日から業務に使えました。",
        "毎回ゼロから作っていた作業がテンプレ化され、残業が目に見えて減りました。",
        "出力の精度が想像以上で、チーム内の標準ツールになっています。",
        "専門知識がなくても扱える点が良く、部署全体に展開しました。",
        "細かい調整が効くので、自分たちの運用にぴったり合わせられました。",
    ]
    n = rng.choice([1, 2])
    out = []
    for _ in range(n):
        out.append({"role": rng.choice(roles), "text": rng.choice(lines)})
    return out

def _use_cases(rng, cat):
    pool = {
        "sales": ["新規提案書のドラフト自動生成", "競合比較資料の作成", "商談議事録の要点整理", "見積根拠の整備"],
        "dev": ["コードレビュー観点の自動抽出", "単体テストケースの生成", "設計書の整合チェック", "障害原因の初期切り分け"],
        "doc": ["社内報告書の体裁統一", "プレゼン資料の初稿作成", "議事録の自動要約", "マニュアルの平易化"],
        "analysis": ["市場動向の多角分析", "設備データの異常検知", "KPIレポートの自動生成", "需要予測の試算"],
        "research": ["技術トレンドの定点収集", "競合・特許の調査", "業界レポートの要約", "社内ナレッジ横断検索"],
        "review": ["契約書の重要条項チェック", "コンプライアンス観点レビュー", "ガイドライン適合確認", "規程の改訂差分抽出"],
        "test": ["テスト手順書の整合点検", "品質指標の可視化", "不良報告書の要点抽出", "工程異常レポート整形"],
        "knowledge": ["社内問い合わせの一次対応", "用語集ベースの回答", "オンボーディング支援", "FAQ自動応答"],
        "service": ["導入PoCの設計支援", "運用手順のナビゲーション", "環境構築のガイド", "利用状況の可視化"],
    }
    cases = pool.get(cat, ["定型業務の自動化", "ドキュメント整備", "情報整理の効率化"])
    k = min(len(cases), rng.choice([2, 3]))
    return rng.sample(cases, k)

def enrich(agent):
    """Asset ID を seed に、ペルソナ向けのデモ用メタを決定論的に付与"""
    rng = random.Random(agent["id"])
    cat = agent["category"]
    uv = agent["uniqueViews"]
    rating = round(rng.uniform(3.6, 4.9), 1)
    diff = rng.choices(["低", "中", "高"], weights=[0.45, 0.40, 0.15])[0]
    api_av = rng.random() < 0.45
    agent.update({
        "rating": rating,
        "ratingCount": max(3, int(uv * rng.uniform(0.06, 0.22)) + rng.randint(2, 14)),
        "certified": (rng.random() < 0.30) or (agent["views"] >= 400),
        "difficulty": diff,
        "department": CAT_DEPT.get(cat) if rng.random() < 0.7 else rng.choice(DEPARTMENTS),
        "effect": _effect(rng, cat),
        "testimonials": _testimonials(rng, cat),
        "useCases": _use_cases(rng, cat),
        "tech": {
            "model": rng.choice(MODELS),
            "integrations": rng.sample(INTEGRATIONS, rng.choice([1, 2, 3])),
            "performance": rng.choice(["応答 〜3秒", "応答 〜5秒", "バッチ処理対応", "リアルタイム応答"]),
            "customizable": rng.random() < 0.65,
        },
        "api": {"available": api_av, "docUrl": "#"},
        "security": {
            "auth": rng.choice(["SSO / SAML", "社内ID連携", "Azure AD"]),
            "dataHandling": rng.choice(["入力データは学習に未使用", "社内閉域で処理", "送信前に自動マスキング"]),
            "compliance": rng.sample(COMPLIANCE, rng.choice([2, 3])),
        },
        "support": {
            "channel": rng.choice(SUPPORT_CH),
            "sla": rng.choice(["平日9-18時 / 翌営業日対応", "平日9-18時 / 当日対応", "ベストエフォート"]),
        },
        "pick": False,
    })
    return agent

def assign_picks(agents, n=9, per_cat=2):
    """rating×人気の複合スコアで、カテゴリ分散させたキュレーション枠を選ぶ"""
    scored = sorted(
        agents,
        key=lambda a: a["rating"] * math.log(a["views"] + 10),
        reverse=True,
    )
    cat_used, picks = {}, 0
    for a in scored:
        if picks >= n:
            break
        c = a["category"]
        if cat_used.get(c, 0) >= per_cat:
            continue
        a["pick"] = True
        cat_used[c] = cat_used.get(c, 0) + 1
        picks += 1

def main():
    df = pd.read_excel(XLSX, sheet_name="アセット")
    art = pd.read_excel(XLSX, sheet_name="Artifacts")

    # Artifact「概要」をAsset IDごとに1件説明文として採用（最初のもの）
    desc_map = {}
    for _, r in art.iterrows():
        aid = r["Asset ID"]
        if aid not in desc_map:
            name = r.get("Artifact Name")
            if pd.notna(name):
                desc_map[aid] = str(name).strip()

    ja = df[df["言語"] == "日本語"].copy()
    ja = ja.sort_values("View Count", ascending=False).reset_index(drop=True)

    agents = []
    for _, r in ja.iterrows():
        aid = int(r["Asset ID"])
        title = str(r["Title"]).strip()
        cat = classify(title)
        pub = parse_date(r["Published On (UTC)"])
        agents.append(enrich({
            "id": aid,
            "title": title,
            "category": cat,
            "views": int(r["View Count"]),
            "uniqueViews": int(r["Unique View Count"]),
            "likes": int(r["Like Count"]),
            "published": pub,
            "owner": clean_owner(r["オーナー"]),
            "description": desc_map.get(aid, ""),
        }))

    assign_picks(agents)

    # カテゴリ件数集計
    cat_count = {}
    for a in agents:
        cat_count[a["category"]] = cat_count.get(a["category"], 0) + 1
    cats = []
    for cid, name, icon, _ in CATEGORIES + [DEFAULT_CAT[:3] + ([],)]:
        if cid in cat_count:
            cats.append({"id": cid, "name": name, "icon": icon, "count": cat_count[cid]})

    data = {
        "meta": {
            "total": len(agents),
            "source": "ai-coe-assetscaling-assets-06092026.xlsx",
            "exportedOn": "2026-06-09",
            "totalViews": int(ja["View Count"].sum()),
            "totalLikes": int(ja["Like Count"].sum()),
            "demo": True,
            "demoFields": DEMO_FIELDS,
        },
        "categories": cats,
        "agents": agents,
    }

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    # file:// でもダブルクリックで動くよう JS 形式でも出力（fetch の CORS 回避）
    OUT_JS.write_text("window.AGENTS_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")

    # ── 検証出力 ──
    print(f"✅ {OUT} 生成 ({len(agents)}件)")
    print("\n=== カテゴリ別件数 ===")
    for c in cats:
        print(f"  {c['icon']} {c['name']:12s} {c['count']:4d}件")
    print("\n=== 各カテゴリ サンプル3件 ===")
    for c in cats:
        samples = [a["title"] for a in agents if a["category"] == c["id"]][:3]
        print(f"\n[{c['name']}]")
        for s in samples:
            print(f"  - {s}")

if __name__ == "__main__":
    main()
