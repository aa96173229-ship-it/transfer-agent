import os
import time
import psycopg2
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# ==========================================================
# 1. 規則資料庫（從 rules.js 轉換）
# ==========================================================

META = {
    "dataUpdated": "2026-12-02",
    "scope": "資訊管理學系學生 → 資工系、電機系、數學系（Demo 範圍；資格比對以資工系最完整）",
}

SRC = {
    "transfer": {
        "short": "轉系辦法",
        "name": "國立中央大學學生轉系、所、組、學程辦法",
        "version": "110.07.08 教育部備查版",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/592069001.pdf",
    },
    "transferOld": {
        "short": "轉系辦法（舊版）",
        "name": "國立中央大學學生轉系、所、組、學程辦法",
        "version": "96.08 備查版片段（舊版）",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/592069001.pdf",
    },
    "transferNotice": {
        "short": "115學年度轉系公告",
        "name": "國立中央大學教務處公告 114學年度學生轉系所事宜",
        "version": "115.03.30 中大教註字第1151100177號（114 年公告原檔已下架，內容相同部分改引 115 年公告）",
        "url": "https://english.ncu.edu.tw/wp-content/uploads/2026/04/115學年轉系申請公告.pdf",
    },
    "transferNotice115": {
        "short": "115學年度轉系公告",
        "name": "國立中央大學教務處公告 115學年度學生轉系所事宜",
        "version": "115.03.30 中大教註字第1151100177號",
        "url": "https://english.ncu.edu.tw/wp-content/uploads/2026/04/115學年轉系申請公告.pdf",
    },
    "minor": {
        "short": "全校輔系辦法",
        "name": "國立中央大學學生修讀輔系、輔學程辦法",
        "version": "114.06.18 教務會議通過",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/423700640.pdf",
    },
    "double": {
        "short": "全校雙主修辦法",
        "name": "國立中央大學學生修讀雙主修辦法",
        "version": "109.07.27 備查版（現行 114/115 版未取得）",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/435451113.pdf",
    },
    "doubleCredits": {
        "short": "雙主修應修學分表",
        "name": "雙主修應修學分一覽表",
        "version": "114學年度",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/336462611.pdf",
    },
    "calendar": {
        "short": "115學年度校曆",
        "name": "國立中央大學115學年度行事曆",
        "version": "115學年度",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/238/2026-2027_ncu_Academic_calendar.pdf",
    },
    "crossApply": {
        "short": "修讀跨域申請系統說明",
        "name": "修讀跨域申請系統使用說明【iNCU 學生端】",
        "version": "20260715 版",
        "url": "https://pdc.adm.ncu.edu.tw/s/reg-form2-04f",
    },
    "doubleCredits115": {
        "short": "雙主修應修學分表（115）",
        "name": "國立中央大學各學士班雙主修應修學分及規定事項一覽表",
        "version": "115學年度",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/202254275.pdf",
    },
    "mathMinor": {
        "short": "數學科學組輔系科目表",
        "name": "理學院「數學系－數學科學組」輔系科目表",
        "version": "教務章則彙編 7-1-4",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/420/421217343.pdf",
    },
    "eeTable": {
        "short": "電機系應修科目表",
        "name": "電機工程學系應修科目表（113 學年度入學新生適用）",
        "version": "備註三 雙主修規定",
        "url": "https://data.ee.ncu.edu.tw/ApproachTableFile?id=148",
    },
    "eeMinor": {
        "short": "電機系輔系科目表",
        "name": "資訊電機學院「電機工程學系」輔系科目表",
        "version": "教務章則彙編 7-1-18",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/346/225220020.pdf",
    },
    "ust114": {
        "short": "台聯大跨校輔雙條件表",
        "name": "台灣聯合大學系統學生申請跨校修讀中央大學輔系／雙主修資格條件一覽表",
        "version": "114 學年度第 1 學期（PDF 已下架，連結為註冊組台聯大專區）",
        "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-1935.php?Lang=zh-tw",
    },
    "csie": {
        "short": "資工系外系生辦法",
        "name": "資訊工程學系規定外系生申請輔系、雙主修作業辦法",
        "version": "114.6.17 系務會議通過",
        "url": "https://www.csie.ncu.edu.tw/static/file/13/1013/img/213/676998464.pdf",
    },
    "program": {
        "short": "學分學程辦法",
        "name": "國立中央大學學生修讀學分學程辦法",
        "version": "106.01.11 修正版",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/850891200.pdf",
    },
    "programOld": {
        "short": "學分學程辦法（舊版）",
        "name": "國立中央大學學生修讀學分學程辦法",
        "version": "96.05.09 修正版（舊版）",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/850891200.pdf",
    },
    "programSet": {
        "short": "學程設置準則",
        "name": "國立中央大學學位學程暨學分學程設置準則",
        "version": "104.04.28 校務會議修正版",
        "url": "https://course.ncu.edu.tw/static/file/14/1014/img/458249039.pdf",
    },
    "univ": {
        "short": "校學士修業辦法",
        "name": "國立中央大學校學士學位修業辦法",
        "version": "114.06.18 教務會議通過",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/207854320.pdf",
    },
    "univSet": {
        "short": "校學士設置準則",
        "name": "國立中央大學校學士學位設置準則",
        "version": "114.07.10 教育部備查版",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/161212201.pdf",
    },
    "univSet113": {
        "short": "校學士設置準則（114.02 版）",
        "name": "國立中央大學校學士學位設置準則",
        "version": "原 114.02.05 備查版已下架，連結為現行版（114.07.10）",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/418/161212201.pdf",
    },
}

PATHS = [
    {"id": "transfer", "name": "轉系", "blurb": "轉到目標系，原系身分結束"},
    {"id": "minor", "name": "輔系", "blurb": "保留本系，另修目標系輔系課程"},
    {"id": "double", "name": "雙主修", "blurb": "保留本系，同時完成兩個主修"},
    {"id": "program", "name": "學分學程", "blurb": "修一組跨領域課程，取得學分證明"},
    {"id": "univ", "name": "校學士", "blurb": "自行規劃跨領域課程，取得校學士學位"},
]

PATH_NAMES = {p["id"]: p["name"] for p in PATHS}

RULES = [
    # ---------- 轉系 ----------
    {
        "id": "t1", "paths": ["transfer"], "src": "transfer", "article": "第七條", "verified": True,
        "text": "轉系作業分初審與複審兩階段：初審由各系組成審查小組，複審由教務長召集各學院院長與相關系主管組成的委員會審定。",
        "keywords": ["初審", "複審", "審查", "轉系", "流程"],
    },
    {
        "id": "t2", "paths": ["transfer"], "src": "transfer", "article": "第八條", "verified": True,
        "text": "轉系須符合轉入系當學年度公告的審查標準；轉系限申請一個系，違反者取消申請或錄取資格。",
        "keywords": ["幾個系", "限申請", "審查標準", "一個系", "轉系", "標準"],
    },
    {
        "id": "t3", "paths": ["transfer"], "src": "transfer", "article": "第九條", "verified": True,
        "text": "經核准轉系後，不得申請變更或撤銷；須完成轉入系的畢業條件才能畢業。",
        "keywords": ["撤銷", "變更", "反悔", "畢業條件", "轉系"],
    },
    {
        "id": "t4", "paths": ["transfer"], "src": "transferNotice115", "article": "公告 說明一", "verified": False,
        "text": "115學年度申請期間為 115/5/4 上午8:30 至 5/14 下午5:00，向註冊組提出，逾期不受理，預計 7/30 放榜；限申請一系，違反者取消申請或錄取資格。每學年日期以教務處公告為準。",
        "keywords": ["時間", "期限", "何時", "申請時間", "轉系", "日期", "5月"],
    },
    {
        "id": "t5", "paths": ["transfer"], "src": "transferNotice115", "article": "公告（名額表）", "verified": False,
        "text": "115學年度預計招收名額（二年級／三年級／四年級）：資管 7/0/0、資工 10/0/0、電機 19/0/0、數學科學組 7/2/0、計算與資料科學組 7/0/0；名額為 0 表示該年級不受理。名額以當年度公告為準。",
        "keywords": ["名額", "幾個", "資工", "電機", "數學", "轉系", "招收"],
    },
    {
        "id": "t6", "paths": ["transfer"], "src": "transferNotice", "article": "公告（轉入年級）", "verified": False,
        "text": "（摘要）轉入年級依申請時點決定：第三學年開始前申請，可轉入性質相近系的三年級，或性質不同系的二年級；自願降級須註明且不得降至一年級。",
        "keywords": ["年級", "降級", "轉入年級", "三年級", "二年級", "轉系"],
    },
    {
        "id": "t7", "paths": ["transfer"], "src": "transfer", "article": "第三、五、十條", "verified": False,
        "text": "（摘要）修業未滿一學年、大學部四年級肄業、休學中者不得申請；名額不超過原核定及分發新生名額 20%；各系自訂審查標準，參採原單位排名權重不超過 50%。",
        "keywords": ["不得申請", "休學", "20%", "排名", "審查標準", "轉系"],
    },
    {
        "id": "t8", "paths": ["transfer"], "src": "transferNotice115", "article": "公告（各系標準）", "verified": False,
        "text": "（摘要）資工：只收二年級；須修過（含當學期）計算機概論、微積分各一學期並修過程式相關課程，相關課程成績須 80 分以上，歷年平均班排名 50% + 審查資料 50%；電機：普通物理與微積分各至少一學期且 ≥60 分、歷學年班排前 50%，班排名 60% + 審查 40%；數學：外系轉入二年級須修微積分上下學期且上學期及格，轉入三年級須上下學期均及格。細節以當年公告為準。",
        "keywords": ["資工", "電機", "數學", "審查標準", "轉系", "標準", "微積分"],
    },

    # ---------- 輔系／雙主修（全校） ----------
    {
        "id": "m1", "paths": ["minor"], "src": "minor", "article": "第二條", "verified": True,
        "text": "學士班學生自第二學年起至修業年限最後一年第二學期止，得申請修讀輔系。",
        "keywords": ["輔系", "申請時間", "何時", "期限", "時間", "年級"],
    },
    {
        "id": "m2", "paths": ["minor"], "src": "minor", "article": "第四條", "verified": False,
        "text": "（摘要）輔系至少修習專業科目 20 學分以上；各系決定至少 30 學分專業必修供修習。各系實際科目另見各輔系應修科目表。",
        "keywords": ["輔系", "學分", "20", "二十", "幾學分", "專業科目"],
    },
    {
        "id": "m3", "paths": ["minor", "double"], "src": "minor", "article": "第三條", "verified": False,
        "text": "（摘要）於校曆期限內向主系提出申請，經審查後送加修單位同意，再由教務長核准；各加修學系可自訂申請資格、條件、名額、應修科目與學分數，全校沒有統一的成績或名次門檻（雙主修辦法第三條同樣授權各系自訂並公告）。",
        "keywords": ["門檻", "條件", "資格", "成績", "名次", "全校", "輔系", "雙主修", "註冊組"],
    },
    {
        "id": "d1", "paths": ["double"], "src": "double", "article": "第二條", "verified": True,
        "text": "自第二學年起至修業年限最後一年第一學期止，得申請修讀性質不同學系的雙主修。（109 備查版；現行版未取得，需核對）",
        "keywords": ["雙主修", "申請時間", "何時", "期限", "時間", "年級"],
    },
    {
        "id": "d2", "paths": ["double"], "src": "doubleCredits115", "article": "115學年度學分表", "verified": False,
        "text": "（摘要）雙主修應修學分：115學年度數學科學組 46+24=70、計算與資料科學組 53+21=74、資管 75（已對照 115 表）；資工 58+21=79、電機 58+27=85 為 114 學年度數字，115 版待核對。",
        "keywords": ["雙主修", "學分", "幾學分", "資工", "電機", "數學", "應修"],
    },
    {
        "id": "d3", "paths": ["minor", "double", "program"], "src": "calendar", "article": "115學年度校曆", "verified": False,
        "text": "（摘要）115學年度第1學期輔系、雙主修、學分學程申請 8/3–9/18（依各系所公告受理時間為準）；第2學期申請 2027/2/1–2/26；轉系與校學士計畫申請 2027/5/1–5/14。",
        "keywords": ["校曆", "時間", "期限", "何時", "日期", "輔系", "雙主修", "學程", "申請時間"],
    },
    {
        "id": "d4", "paths": ["minor", "double", "program"], "src": "crossApply", "article": "使用說明", "verified": True,
        "text": "學士班雙主修、輔系、學分學程改由 iNCU「修讀跨域申請」線上申請（研究生仍用紙本）。簽核順序：主修學系經辦→主修學系主任→加修學系經辦→加修學系主任→註冊組；流程無退回補件機制，任一關審核不通過即結案，同一學期不得再申請相同項目。",
        "keywords": ["線上", "申請", "iNCU", "流程", "怎麼申請", "輔系", "雙主修", "學程", "補件"],
    },
    {
        "id": "mm1", "dept": "數學系", "paths": ["minor", "double"], "src": "ust114", "article": "數學系列", "verified": True,
        "text": "數學系的輔系與雙主修在台聯大跨校申請條件表中，名額與申請資格皆列「無限制」。此表適用於清大、陽明交大、政大學生；本校生是否另有條件請向數學系辦確認。",
        "keywords": ["數學", "輔系", "雙主修", "條件", "門檻", "資格"],
    },
    {
        "id": "ee1", "dept": "電機系", "paths": ["double"], "src": "eeTable", "article": "備註三", "verified": True,
        "text": "電機系雙主修依本校學生修讀雙主修辦法辦理，並應修滿應修科目表規定學分後才取得雙主修畢業資格；表中未對外系生另訂成績或名次門檻。",
        "keywords": ["電機", "雙主修", "條件", "門檻", "資格"],
    },
    {
        "id": "ee2", "dept": "電機系", "paths": ["minor"], "src": "eeMinor", "article": "備註", "verified": True,
        "text": "電機系輔系：須修滿表列課程 46 學分，類似科目之抵免需經電機系認可，扣除免修外至少加修 20 學分以上。",
        "keywords": ["電機", "輔系", "學分", "幾學分", "抵免"],
    },
    {
        "id": "mm2", "dept": "數學系", "paths": ["minor"], "src": "mathMinor", "article": "備註一、二", "verified": True,
        "text": "數學科學組輔系：免修後至少修習 23 學分；科目名稱相同者，以在數學系修習為限。",
        "keywords": ["數學", "輔系", "學分", "幾學分", "科目"],
    },

    # ---------- 資工系 輔系／雙主修 ----------
    {
        "id": "c1", "dept": "資工系", "paths": ["minor", "double"], "src": "csie", "article": "第 1 點", "verified": True,
        "text": "適用對象為本校其他學系大學部二年級（含）以上的在學學生。",
        "keywords": ["資工", "輔系", "雙主修", "年級", "對象"],
    },
    {
        "id": "c2", "dept": "資工系", "paths": ["minor", "double"], "src": "csie", "article": "第 2 點", "verified": True,
        "text": "近兩學期不及格科目須未達二科，且兩學期的名次都要在全班前四分之一以內。申請時拿不到名次證明可先收件、事後補件，補件後不符則申請無效。",
        "keywords": ["資工", "輔系", "雙主修", "名次", "不及格", "成績", "條件"],
    },
    {
        "id": "c3", "dept": "資工系", "paths": ["minor", "double"], "src": "csie", "article": "第 3 點", "verified": True,
        "text": "須修過計算機概論，並修過程式相關課程（如計算機實習、Python、程式設計），兩者成績均須 80 分以上；課程是否符合由系上認定（114.6.17 修正）。",
        "keywords": ["資工", "計算機概論", "計概", "程式", "80", "條件", "輔系", "雙主修"],
    },
    {
        "id": "c4", "dept": "資工系", "paths": ["minor", "double"], "src": "csie", "article": "第 4 點", "verified": True,
        "text": "符合條件者須於當學期向系上申請，經系上會議審查通過，才能從當學期起成為輔系或雙主修。",
        "keywords": ["資工", "申請", "審查", "系務會議", "輔系", "雙主修"],
    },

    # ---------- 學分學程 ----------
    {
        "id": "p1", "paths": ["program"], "src": "program", "article": "第三條", "verified": True,
        "text": "學生於修業最後一學期、校曆規定截止日期前（不含延長修業年限）可申請修讀學分學程。舊版（96 年版）則是第二學年起至最後一學年第一學期止，兩版不同，需確認現行版。",
        "keywords": ["學分學程", "學程", "申請時間", "何時", "期限", "時間"],
    },
    {
        "id": "p2", "paths": ["program"], "src": "program", "article": "第四條", "verified": True,
        "text": "於校曆規定期限內向所屬系提出申請，經審查確有修讀能力者，送開設學程的單位主管同意，再由教務長核准。",
        "keywords": ["學分學程", "學程", "流程", "申請", "核准"],
    },
    {
        "id": "p3", "paths": ["program"], "src": "program", "article": "第二條", "verified": False,
        "text": "各學分學程可自行訂定申請資格與條件，並公告周知，因此每個學程的門檻不同。",
        "keywords": ["學分學程", "學程", "資格", "條件", "門檻"],
    },
    {
        "id": "p4", "paths": ["program"], "src": "programSet", "article": "第五條第二款", "verified": True,
        "text": "學分學程的課程規劃至少為 15 學分。",
        "keywords": ["學分學程", "學程", "15", "十五", "幾學分", "最低學分", "學分"],
    },
    {
        "id": "p5", "paths": ["program"], "src": "programSet", "article": "第七條第二款", "verified": True,
        "text": "學生不得因修習學分學程而申請延長修業年限。",
        "keywords": ["學分學程", "學程", "延長", "修業年限", "延畢"],
    },

    # ---------- 校學士 ----------
    {
        "id": "u1", "paths": ["univ"], "src": "univ", "article": "第二條", "verified": True,
        "text": "學士班學生於修業年限最後一年第一學期開始前（不含延長修業年限），依校曆期限提出申請；每位學生以核准一個校學士學位為限。",
        "keywords": ["校學士", "申請時間", "何時", "期限", "時間"],
    },
    {
        "id": "u2", "paths": ["univ"], "src": "univ", "article": "第三條", "verified": True,
        "text": "須先與校學士學習規劃師會談，再提計畫書送校學士辦公室，由審查小組審查；結果於次學期開學前公告。",
        "keywords": ["校學士", "計畫書", "會談", "規劃師", "審查", "流程", "申請"],
    },
    {
        "id": "u3", "paths": ["univ"], "src": "univSet", "article": "第三條", "verified": False,
        "text": "申請者的修課須顯示具跨領域方向，並依規定提出計畫書。",
        "keywords": ["校學士", "跨領域", "計畫書", "條件"],
    },
    {
        "id": "u4", "paths": ["univ"], "src": "univSet113", "article": "第五條", "verified": True,
        "text": "修讀校學士學位的人數，每學年原則上不超過本校學士班二年級人數的 1.5%。（114.02 版片段，需核對現行版）",
        "keywords": ["校學士", "名額", "人數", "1.5", "限制"],
    },
    {
        "id": "u5", "paths": ["univ"], "src": "univSet113", "article": "第六條", "verified": True,
        "text": "修讀領域專長模組、學分學程或輔系等的相同科目，不得重複採計為畢業學分。（114.02 版片段，需核對現行版）",
        "keywords": ["校學士", "重複", "採計", "畢業學分", "學分學程", "輔系"],
    },
    {
        "id": "u6", "paths": ["univ"], "src": "univSet", "article": "課程組合", "verified": False,
        "text": "（摘要）課程組合須在領域專長模組、學分學程、輔系三類中至少選四項（其中一項須為領域專長模組），並涵蓋至少兩個學院。",
        "keywords": ["校學士", "課程組合", "領域專長", "學院", "四項", "條件"],
    },
    # ---------- 備審資料條文 ----------
    {
        "id": "x1", "paths": ["transfer"], "src": "transferNotice", "article": "公告 說明二(2)", "verified": True,
        "text": "轉系須填具經家長或監護人簽章認可的轉系所申請表一份，檢附成績單，自行送交轉入、轉出系所核章後，於申請期限內繳回註冊組；系所規定文件請送轉入系所。",
        "keywords": ["備審", "備審資料", "文件", "申請表", "簽章", "繳交", "資料", "準備", "成績單", "轉系"],
    },
    {
        "id": "x2", "dept": "資工系", "paths": ["transfer"], "src": "transferNotice", "article": "公告（資工系標準）", "verified": False,
        "text": "（摘要）資工系轉系審查資料：成績單、資工相關具體成果（程式競賽、獎狀、專題、作品等）、英文能力證明及其他有助審查資料，頁數限制十頁以內。",
        "keywords": ["資工", "備審", "備審資料", "審查資料", "作品", "英文", "成果", "頁數", "準備", "轉系"],
    },
    {
        "id": "x3", "dept": "電機系", "paths": ["transfer"], "src": "transferNotice", "article": "公告（電機系標準）", "verified": False,
        "text": "（摘要）電機系轉系審查資料列為「個人資料（含成績單及其他有助審查資料）」，未另列文件清單。",
        "keywords": ["電機", "備審", "備審資料", "審查資料", "準備", "轉系"],
    },
    {
        "id": "x4", "dept": "數學系", "paths": ["transfer"], "src": "transferNotice", "article": "公告（數學系標準）", "verified": False,
        "text": "（摘要）數學系轉系由系上審查成績及相關資料，公告未列明應繳文件，依系所規定文件辦理，請洽系辦。",
        "keywords": ["數學", "備審", "備審資料", "審查資料", "準備", "轉系"],
    },
]

DEPT_RULES = {
    "資工系": {
        "covered": True,
        "fullName": "資訊工程學系",
        "minorDouble": {
            "src": "csie",
            "minYear": 2,
            "failLimit": 2,
            "csIntroMin": 80,
            "needProgramming": True,
            "progMin": 80,
        },
        "docs": {
            "transfer": [
                {"t": "資工相關具體成果", "note": "例如程式競賽、獎狀、專題、作品等（摘要）。", "src": "transferNotice", "article": "公告（資工系標準）", "verified": False, "kind": "official"},
                {"t": "英文能力證明", "note": "（摘要）", "src": "transferNotice", "article": "公告（資工系標準）", "verified": False, "kind": "official"},
                {"t": "其他有助審查的資料", "note": "審查資料總頁數限制十頁以內（摘要）。", "src": "transferNotice", "article": "公告（資工系標準）", "verified": False, "kind": "official"},
                {"t": "計算機概論、微積分、程式相關課程的成績證明", "note": "資格：須修過（含當學期）；成績門檻以公告為準，程式課是否符合由系上認定（摘要）。成績單即可佐證。", "src": "transferNotice", "article": "公告（資工系標準）", "verified": False, "kind": "official"},
                {"t": "原系班級名次證明", "note": "審查含歷年平均成績班級名次 50%；公告未載明名次證明由誰提供，請向註冊組確認。", "src": "transferNotice", "article": "公告（資工系標準）", "verified": False, "kind": "official"},
                {"t": "轉系動機與修課規劃說明", "note": "官方未要求，但審查資料占 50%，有助說明你的動機。", "kind": "suggest"},
            ],
            "minorDouble": [
                {"t": "近兩學期成績單與名次證明", "note": "申請時拿不到名次證明可先收件、事後補件，補件後不符則申請無效。", "src": "csie", "article": "第 2 點", "verified": True, "kind": "official"},
                {"t": "計算機概論成績（80 分以上）", "note": "以成績單證明。", "src": "csie", "article": "第 3 點", "verified": True, "kind": "official"},
                {"t": "程式相關課程修課證明", "note": "如計算機實習、Python、程式設計；是否符合由系上認定。", "src": "csie", "article": "第 3 點", "verified": True, "kind": "official"},
                {"t": "當學期向系上提出申請", "note": "經系上會議審查通過，才能從當學期起成為輔系或雙主修。申請書格式請向系辦確認。", "src": "csie", "article": "第 4 點", "verified": True, "kind": "official"},
            ],
        },
        "contact": {
            "office": "資訊工程學系系辦",
            "phone": "03-422-7151 轉 35200、35250–35252",
            "email": "ncu4500@ncu.edu.tw",
            "url": "https://www.csie.ncu.edu.tw/",
            "note": "取自系網站頁尾與 ColleGo 系所資料",
        },
        "transfer": {
            "quota2": 10,
            "quota3": 0,
            "quotaYear": "115",
            "credits": 79,
            "onlyYear2": True,
            "req": {"cs": True, "csMin": 80, "calc": 1, "calcMin": 80, "prog": True, "progMin": 80},
            "standard": "只收二年級；計算機概論、微積分各一學期並修過程式相關課程，相關課程成績須 80 分以上；歷年平均班排名 50% + 審查資料 50%（摘要）",
        },
    },
    "電機系": {
        "covered": False,
        "fullName": "電機工程學系",
        "minorDoubleInfo": {
            "label": "未查到門檻，需系辦確認",
            "notes": [
                "電機系應修科目表（113 學年度入學適用）備註三：雙主修「依本校學生修讀雙主修辦法辦理」，表中沒有對外系生另訂成績或名次門檻；表中也沒有輔系規定。",
                "全校雙主修辦法第三條：經審查確具修讀能力後，送加修學系主管同意、教務長核准；各系可另訂申請資格並公告。目前未找到電機系另行公告的條件。",
                "電機系輔系科目表：須修滿表列課程 46 學分，類似科目抵免需經電機系認可，扣除免修後至少加修 20 學分；表中沒有申請資格或成績門檻。",
                "雙主修應修學分：85（114 學年度學分表，115 版待核對）。",
            ],
        },
        "docs": {
            "transfer": [
                {"t": "個人資料（含成績單及其他有助審查資料）", "note": "公告僅列此一項，未另列文件清單（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
                {"t": "普通物理、微積分的成績證明", "note": "資格：各至少一學期且成績達 60 分以上；成績單即可佐證（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
                {"t": "原系班級名次證明", "note": "資格要求歷學年平均成績班排名前 50%（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
            ],
            "minorDouble": [
                {"t": "歷年成績單（含名次，線上申請時上傳）", "note": "透過 iNCU「修讀跨域申請」上傳；流程無退回補件機制，送出前請確認齊全。", "src": "crossApply", "article": "使用說明", "verified": True, "kind": "official"},
                {"t": "電機系是否另有申請條件", "note": "應修科目表未列門檻，但各系可另訂條件並公告；未找到成文公告，請洽系辦確認。", "kind": "unknown"},
            ],
        },
        "contact": {
            "office": "電機工程學系系辦",
            "phone": "03-422-7151 轉 34567、34568",
            "email": "eeoffice@ee.ncu.edu.tw",
            "url": "https://www2.ee.ncu.edu.tw/",
            "note": "取自電機系網站頁尾",
        },
        "transfer": {
            "quota2": 19,
            "quota3": 0,
            "quotaYear": "115",
            "credits": 85,
            "req": {"calc": 1, "physics": 60, "calcMin": 60, "rankTop": 50},
            "standard": "普通物理與微積分各至少一學期且 ≥60 分；歷學年班排前 50%；班排名 60% + 審查 40%（摘要）",
        },
    },
    "數學系": {
        "covered": False,
        "fullName": "數學系",
        "minorDoubleInfo": {
            "label": "未查到門檻，需系辦確認",
            "notes": [
                "數學系輔系／雙主修在台聯大跨校申請條件表中，名額與資格皆列「無限制」（台聯大跨校輔雙條件表，114-1）；本校生是否另有條件，未找到成文依據。",
                "數學科學組輔系：免修後至少修 23 學分，同名科目須在數學系修習（數學科學組輔系科目表）。",
                "雙主修應修學分（115 學年度）：數學科學組 70、計算與資料科學組 74。",
            ],
        },
        "docs": {
            "transfer": [
                {"t": "系所規定文件（公告未列明）", "note": "數學系由系上審查成績及相關資料；公告未列明應繳文件，請洽系辦確認（摘要）。", "src": "transferNotice", "article": "公告（數學系標準）", "verified": False, "kind": "unknown"},
                {"t": "微積分上下學期的成績證明", "note": "外系轉二年級須修微積分上下學期且上學期及格（摘要）；成績單即可佐證。", "src": "transferNotice", "article": "公告（數學系標準）", "verified": False, "kind": "official"},
            ],
            "minorDouble": [
                {"t": "歷年成績單（線上申請時上傳）", "note": "透過 iNCU「修讀跨域申請」上傳；流程無退回補件機制，送出前請確認齊全。", "src": "crossApply", "article": "使用說明", "verified": True, "kind": "official"},
                {"t": "輔系修課規劃（數學科學組至少 23 學分）", "note": "同名科目須在數學系修習。計算與資料科學組輔系學分請見其輔系科目表。", "src": "mathMinor", "article": "備註一、二", "verified": True, "kind": "official"},
                {"t": "本校生是否有額外申請條件", "note": "跨校條件表列「無限制」，本校生規定未找到成文依據，請洽系辦確認。", "kind": "unknown"},
            ],
        },
        "contact": {
            "office": "數學系系辦",
            "phone": "03-422-7151 轉 65117",
            "email": "head@math.ncu.edu.tw",
            "url": "https://www.math.ncu.edu.tw/",
            "note": "電話取自校內分機表與數學系公告；信箱為系徵聘公告所列系主任收件信箱，一般詢問建議先打電話",
        },
        "transfer": {
            "quota2": 7,
            "quota3": 2,
            "quotaYear": "115",
            "credits": 70,
            "year3Note": "數學科學組 115 學年度有三年級名額 2 名：外系轉入三年級須微積分上下學期均及格（計算與資料科學組三年級為 0）。",
            "req": {
                "calc": 1,
                "calcNote": "外系轉入二年級須修習微積分上下學期，且上學期及格（下學期可未及格）；請確認上下學期都有修。",
            },
            "standard": "外系轉入二年級須修微積分上下學期且上學期及格；擇優錄取（摘要；數學科學組／計算與資料科學組二年級各 7 名）",
        },
    },
}

DOCS = {
    "common": {
        "transfer": [
            {"t": "轉系所申請表（需家長或監護人簽章）", "note": "向註冊組洽取，或到教務處網站下載。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
            {"t": "歷年成績單", "note": "與申請表一併送交。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
            {"t": "轉入系、轉出系（資管系）核章", "note": "申請表須先送轉入、轉出系所核章，再於期限內繳回註冊組。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
            {"t": "轉入系規定的審查資料", "note": "系所規定文件請送轉入系所，內容見下方各系。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
            {"t": "若願意降轉：在申請表內註明", "note": "自願降級須註明，且不得降至一年級（摘要）。", "src": "transferNotice", "article": "公告（轉入年級）", "verified": False, "kind": "official"},
        ],
        "program": [
            {"t": "向所屬系提出學分學程申請", "note": "於校曆規定期限內提出，經學程單位主管同意後由教務長核准。", "src": "program", "article": "第四條", "verified": True, "kind": "official"},
            {"t": "各學程自訂的申請資格文件", "note": "每個學程門檻不同，須另查該學程公告。", "src": "program", "article": "第二條", "verified": False, "kind": "official"},
        ],
        "univ": [
            {"t": "先與校學士學習規劃師會談", "note": "申請流程的第一步。", "src": "univ", "article": "第三條", "verified": True, "kind": "official"},
            {"t": "校學士學習計畫書", "note": "須顯示跨領域方向，送校學士辦公室審查。", "src": "univSet", "article": "第三條", "verified": True, "kind": "official"},
            {"t": "課程組合規劃（四項、跨兩學院）", "note": "領域專長模組、學分學程、輔系三類至少選四項，其中一項須為領域專長模組，涵蓋至少兩個學院（摘要）。", "src": "univSet", "article": "課程組合", "verified": False, "kind": "official"},
        ],
    },
}

ALL_DEPTS = [
    {"college": "文學院", "depts": ["中國文學系", "英美語文學系", "法國語文學系", "文學院學士班"]},
    {"college": "理學院", "depts": ["數學系", "物理學系", "化學學系", "光電科學與工程學系", "理學院學士班"]},
    {"college": "工學院", "depts": ["土木工程學系", "機械工程學系", "化學工程與材料工程學系", "工學院學士班"]},
    {"college": "管理學院", "depts": ["企業管理學系", "資訊管理學系", "經濟學系", "財務金融學系"]},
    {"college": "資訊電機學院", "depts": ["電機工程學系", "資訊工程學系", "通訊工程學系", "資電學院學士班"]},
    {"college": "地球科學學院", "depts": ["大氣科學系", "地球科學系", "太空科學與工程學系", "地球科學學院學士班"]},
    {"college": "客家學院", "depts": ["客家語文暨社會科學學系"]},
    {"college": "生醫理工學院", "depts": ["生命科學系", "生醫科學與工程學系"]},
]

SUPPORTED_BY_FULLNAME = {
    "資訊工程學系": "資工系",
    "電機工程學系": "電機系",
    "數學系": "數學系",
}

SHORT_TO_FULLNAME = {v: k for k, v in SUPPORTED_BY_FULLNAME.items()}

HOME_DEPT = "資訊管理學系"

REGISTRAR = {
    "office": "教務處註冊組（轉系申請）",
    "phone": "03-422-7151 轉 57124",
    "email": "chienhui@ncu.edu.tw",
    "note": "取自 114 學年度教務處公文承辦人資訊，承辦人可能異動，請以教務處網站為準",
}

HISTORY_NOTE = (
    "116 學年度轉系公告尚未發布（依往年慣例，轉系申請約在 5 月，公告會更早出現）。"
    "下列為往年公告，名額與標準每年可能調整，申請前請以當年公告為準。"
)

HURL = {
    "n114": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
    "std": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/326/177099736.pdf",
    "dbl114": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/304/843274577.pdf",
    "dbl115": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
    "n115": "https://english.ncu.edu.tw/wp-content/uploads/2026/04/115學年轉系申請公告.pdf",
}

HISTORY = {
    "資工系": [
        {
            "year": "115",
            "level": "official",
            "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "招收名額：二年級 10 人、三年級 0 人（只收二年級）。",
                "資格：須修習（含當學期）計算機概論及微積分各一學期，並修過程式相關課程（由系上認定），相關課程成績須 80 分以上。",
                "審查：歷年平均成績班級名次 50% + 審查資料 50%；審查資料頁數限 10 頁內。",
            ],
            "url": HURL["n115"],
        },
        {
            "year": "114",
            "level": "official",
            "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 10 人、三年級 0 人。",
                "資格：須修習（含當學期）計算機概論及微積分各一學期，成績均須 80 分以上。",
                "審查：歷年平均成績班級名次 50% + 審查資料 50%；審查資料頁數限 10 頁內。",
                "雙主修應修 79 學分（必修 58 + 選修 21）。",
            ],
            "url": HURL["n114"],
        },
    ],
    "電機系": [
        {
            "year": "115",
            "level": "official",
            "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "招收名額：二年級 19 人、三年級 0 人、四年級 0 人。",
                "資格（轉二年級）：普通物理與微積分各至少一學期，成績 60 分以上；歷學年班級名次須在前 50%。",
                "審查：歷學年班級名次 60% + 審查成績 40%。",
            ],
            "url": HURL["n115"],
        },
        {
            "year": "114",
            "level": "official",
            "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 19 人、三年級 0 人。",
                "資格（轉二年級）：普通物理與微積分各至少一學期，成績 60 分以上；歷學年班級名次須在前 50%。",
                "審查：歷學年班級名次 60% + 審查成績 40%；經系招生委員會審查後送校轉系審查委員會。",
                "雙主修應修 85 學分（必修 58 + 選修 27）。",
            ],
            "url": HURL["n114"],
        },
    ],
    "數學系": [
        {
            "year": "115",
            "level": "official",
            "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "招收名額：數學科學組 二年級 7 人、三年級 2 人；計算與資料科學組 二年級 7 人、三年級 0 人。",
                "資格：外系轉二年級須修微積分上下學期且上學期及格；轉三年級須上下學期均及格；本系兩組互轉不受限。",
                "審查：系方審查成績及相關資料，擇優錄取。",
            ],
            "url": HURL["n115"],
        },
        {
            "year": "114",
            "level": "official",
            "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 7 人、三年級 0 人。",
                "資格（外系轉二年級）：修習微積分上下學期，且上學期須及格。",
                "審查：系方審查成績及相關資料，擇優錄取。",
                "雙主修應修學分：數學科學組 70、計算與資料科學組 74。",
            ],
            "url": HURL["n114"],
        },
    ],
}

FALLBACK = (
    "目前收錄的官方文件裡找不到這個問題的依據，不提供猜測。請洽教務處或該系系辦確認。"
)


# ==========================================================
# 2. 各跨域方式應修科目與學分學程資料（從 courses.js 轉換）
# ==========================================================

def c(n: str, cr: int, m: str, need: int = 1) -> dict:
    return {"n": n, "cr": cr, "m": m, "need": need}


DEPTS = {
    "資訊工程學系": {
        "short": "資工系",
        "basis": "資訊工程學系系訂必修（教務處各系應修科目表，摘要）",
        "double": {"elective": 21, "total": 79},
        "must": [
            c("微積分（上／下）", 6, r"微積分", 2),
            c("計算機概論 I", 3, r"^計算機概論I?$"),
            c("計算機概論 II", 3, r"^計算機概論II$"),
            c("計算機實習 I／II", 2, r"^計算機實習", 2),
            c("工程數學", 3, r"^工程數學$"),
            c("數位系統導論", 3, r"數位系統導論"),
            c("數位系統實驗", 1, r"數位系統實驗"),
            c("離散數學", 3, r"離散數學"),
            c("線性代數", 3, r"線性代數"),
            c("資料結構", 3, r"資料結構"),
            c("組合語言與系統程式", 3, r"組合語言"),
            c("機率與統計", 3, r"機率與統計|機率統計"),
            c("程式語言", 3, r"^程式語言$"),
            c("作業系統", 3, r"作業系統"),
            c("計算機組織", 3, r"計算機組織"),
            c("演算法", 3, r"演算法"),
            c("計算機網路", 3, r"計算機網路"),
            c("專題實驗", 4, r"專題實驗", 2),
            c("編譯器", 3, r"編譯器"),
        ],
    },
    "電機工程學系": {
        "short": "電機系",
        "basis": "電機工程學系系訂必修（教務處各系應修科目表，摘要）",
        "double": {"elective": 27, "total": 85},
        "must": [
            c("微積分（上／下）", 6, r"微積分", 2),
            c("普通物理 A（上／下）", 6, r"普通物理", 2),
            c("普物實驗（上／下）", 2, r"普物實驗|普通物理實驗", 2),
            c("計算機概論 I", 3, r"^計算機概論I?$"),
            c("計算機概論實習", 1, r"計算機概論實習"),
            c("數位系統導論", 3, r"數位系統導論"),
            c("工程數學－線性代數", 3, r"線性代數"),
            c("數位邏輯實驗", 1, r"數位邏輯實驗"),
            c("工程數學－微分方程", 3, r"微分方程"),
            c("電路學 I／II", 6, r"電路學", 2),
            c("電子學 I／II", 6, r"電子學", 2),
            c("電子電路實驗 I／II／III", 3, r"電子電路實驗", 3),
            c("電磁學 I／II", 6, r"電磁學", 2),
            c("工程數學－複變", 3, r"複變"),
            c("信號與系統", 3, r"信號與系統"),
            c("畢業專題", 3, r"畢業專題"),
        ],
    },
    "數學系": {
        "short": "數學系",
        "basis": "數學系計算與資料科學組組訂必修（115 學年度入學應修科目表，共 53 學分）",
        "double": {"elective": None, "total": "70／74（依組別）"},
        "must": [
            c("微積分（上／下）", 8, r"微積分", 2),
            c("線性代數 I／II", 6, r"線性代數", 2),
            c("基礎數學", 3, r"基礎數學"),
            c("計算機概論 I（須於數學系修習，不得以外系課程抵修）", 3, r"^$"),
            c("科學計算導論", 3, r"科學計算導論"),
            c("普通物理 B／普通化學／普通生物學（三科擇一）", 6, r"普通物理B|普通化學|普通生物", 2),
            c("分析導論 I／II", 6, r"分析導論", 2),
            c("機率論", 3, r"機率論"),
            c("數值線性代數", 3, r"數值線性代數"),
            c("數學建模", 3, r"數學建模"),
            c("統計學", 3, r"^統計學$"),
            c("數值微分方程", 3, r"數值微分方程"),
            c("最佳化方法與應用", 3, r"最佳化方法"),
        ],
    },
}

CURRICULUM_PATHS = [
    {"id": "transfer", "name": "轉系", "note": "轉入後，仍需修習該系的系訂必修科目。"},
    {"id": "double", "name": "雙主修", "note": "保留本系，同時完成另一個主修：需修畢該系雙主修必修，並另修選修學分。"},
    {"id": "minor", "name": "輔系", "note": "保留本系，另修該系專業科目 20 學分以上（各系實際科目以輔系應修科目表為準）。"},
    {"id": "program", "name": "學分學程", "note": "修一組跨領域課程，取得學分證明；不必轉系，也不延長修業年限。"},
    {"id": "univ", "name": "校學士", "note": "自行規劃跨領域課程組合。"},
]

# 原 in.ncu.edu.tw/ncu57170 的 PDF 已全部下架（12/3 檢查皆 404），改連課務組 115 學年度學分學程清單列出的各學程頁面
PROGRAMS = [
    {
        "id": "law-politics",
        "name": "法律與政治學分學程",
        "credits": 18,
        "url": "https://cge.ncu.edu.tw/%E5%AD%B8%E5%88%86%E5%AD%B8%E7%A8%8B/",
        "ver": "112.06.14 教務會議通過",
        "intro": "修得 18 學分以上，成績單加註「修畢法律與政治學分學程」；其中含 8 學分以上通識課程（核心必修或選修）者，可申請免修全部 14 學分通識課程。",
        "groups": [
            {
                "title": "必修（4 學分）",
                "courses": [
                    ["CC0416", "法律的世界", 2],
                    ["CC0418", "當代政治分析", 2],
                ],
            },
            {
                "title": "法律領域選修（至少 4 學分）",
                "courses": [
                    ["GS2175", "憲法", 3],
                    ["GS3077", "行政法", 3],
                    ["GS3087", "刑法概論", 2, "與刑法總則二選一"],
                    ["GS3086", "刑法總則", 2, "與刑法概論二選一"],
                    ["LG0001", "民法總則", 2],
                    ["LG0010", "民法親屬", 2],
                    ["GS3340", "智慧財產權法", 2, "與智慧財產權概論二選一"],
                    ["GS3080", "智慧財產權概論", 2, "與智慧財產權法二選一"],
                    ["GS4528", "人工智慧與法律", 2],
                    ["GS3075", "國際法", 2],
                ],
            },
            {
                "title": "政治領域選修（至少 4 學分）",
                "courses": [
                    ["GS3132", "行政學導論", 2, "與行政學二選一"],
                    ["HK3026", "行政學", 3, "與行政學導論二選一"],
                    ["GS3131", "公共政策導論", 2],
                    ["HK4033", "公共管理", 3],
                    ["GS3125", "公民社會與民主行政發展", 2],
                    ["GS3121", "電子治理與網路公民", 2],
                    ["GS3303", "國會改革與國家發展", 2],
                    ["HK2023", "地方政府與政治", 3],
                    ["GS3126", "國際關係概論", 2],
                    ["GS3038", "國際政治", 2],
                    ["HK4008", "國際政治", 2],
                    ["GS3074", "國際組織", 2],
                ],
            },
        ],
    },
    {"id": "law", "name": "法律學分學程", "credits": 20, "url": "https://course.ncu.edu.tw/p/412-1014-2059.php?Lang=zh-tw", "ver": "113.06.19 教務會議通過"},
    {"id": "ba", "name": "企業管理學分學程", "credits": 24, "url": "https://ba.mgt.ncu.edu.tw/coursea.php?tid=5", "ver": "114.12.17 教務會議修正通過"},
    {"id": "fin", "name": "財務金融學分學程", "credits": 24, "url": "https://fm.mgt.ncu.edu.tw/zh-TW/category/course", "ver": "114.01.07 教務會議修正通過"},
    {"id": "acc", "name": "會計學分學程", "credits": 24, "url": "https://fm.mgt.ncu.edu.tw/zh-TW/category/course", "ver": "114.01.07 教務會議修正通過"},
    {"id": "startup", "name": "創意與創業學分學程", "credits": 15, "url": "https://www.ceecs.ncu.edu.tw/Course.aspx", "ver": "111.01.12 教務會議修正通過"},
    {"id": "ai-cross", "name": "人工智慧跨域應用學分學程", "credits": 15, "url": "https://cge.ncu.edu.tw/%E5%AD%B8%E5%88%86%E5%AD%B8%E7%A8%8B/", "ver": "114.01.07 教務會議通過"},
    {"id": "taica", "name": "人工智慧學程聯盟（TAICA）四類學分學程", "credits": 15, "url": "https://sites.google.com/view/taica-ncu/", "ver": "114.10.08 教務會議通過"},
    {"id": "smart-mfg", "name": "跨校「智慧製造」學分學程", "credits": 15, "url": "https://www.me.ncu.edu.tw/", "ver": "113.06.19 教務會議修正通過"},
    {"id": "semi", "name": "前瞻半導體學分學程", "credits": 33, "url": "https://course.ncu.edu.tw/p/412-1014-2515.php?Lang=zh-tw", "ver": "114.10.08 教務會議修正通過"},
    {"id": "honor", "name": "跨領域榮譽學分學程", "credits": None, "url": "https://cge.ncu.edu.tw/%E5%AD%B8%E5%88%86%E5%AD%B8%E7%A8%8B/", "ver": "114.12.17 教務會議通過"},
]


# ==========================================================
# 3. 轉換為 RAG 向量文本並寫入 Neon
# ==========================================================

def format_source(src_key: str, article: str = "", verified: bool = True) -> str:
    if not src_key or src_key not in SRC:
        return ""
    s = SRC[src_key]
    status_label = "已核對官方原文" if verified else "依公告摘要"
    art_part = f"・{article}" if article else ""
    return (
        f"出處：{s['short']}{art_part}（{s['name']}，版本：{s['version']}，"
        f"狀態：{status_label}，網址：{s['url']}）"
    )


def format_doc_item(item: dict) -> str:
    kind_map = {
        "official": "官方規定文件",
        "suggest": "建議（非官方要求）",
        "unknown": "尚未查得明確規定（請洽系辦）",
    }
    kind_str = kind_map.get(item.get("kind", "official"), "官方規定文件")
    verified = item.get("verified", True)
    summary_tag = "【依公告摘要】" if (item.get("kind") == "official" and not verified) else ""
    src_str = format_source(item.get("src", ""), item.get("article", ""), verified)
    return f"- {item['t']} [{kind_str}]{summary_tag}：{item['note']} {src_str}".strip()


def build_records() -> list[tuple[str, str]]:
    records: list[tuple[str, str]] = []

    # 1. 路徑總覽與修課原則
    paths_desc = "；".join(f"{p['name']}（{p['blurb']}）" for p in PATHS)
    curr_paths_desc = "；".join(f"{p['name']}：{p['note']}" for p in CURRICULUM_PATHS)
    records.append((
        "全校共用",
        f"【申請路徑總覽】資料更新日期：{META['dataUpdated']}，適用範圍：{META['scope']}。"
        f"預設本系：{HOME_DEPT}。可選跨領域與轉系路徑包含：{paths_desc}。"
        f"各路徑修課原則：{curr_paths_desc}"
        f"（未收錄依據時之說明：{FALLBACK}）"
    ))

    # 2. 逐條法規與公告條文（RULES）
    for r in RULES:
        raw_dept = r.get("dept", "全校共用")
        full_dept = SHORT_TO_FULLNAME.get(raw_dept, raw_dept)
        dept_label = f"{full_dept}（{raw_dept}）" if raw_dept != full_dept else full_dept
        path_labels = "、".join(PATH_NAMES.get(p, p) for p in r["paths"])
        src_info = format_source(r["src"], r["article"], r["verified"])
        kw_str = "、".join(r.get("keywords", []))
        content = (
            f"【法規條文｜{path_labels}】適用單位：{dept_label}｜"
            f"內容：{r['text']}｜{src_info}｜關鍵字：{kw_str}"
        )
        records.append((full_dept, content))

    # 3. 各系細則（DEPT_RULES）
    for short_dept, info in DEPT_RULES.items():
        full_dept = info["fullName"]
        tr = info["transfer"]

        extra_notes = []
        if tr.get("onlyYear2"):
            extra_notes.append("僅招收二年級")
        if tr.get("year3Note"):
            extra_notes.append(tr["year3Note"])
        if tr.get("req", {}).get("calcNote"):
            extra_notes.append(tr["req"]["calcNote"])

        md_text = ""
        if "minorDouble" in info:
            md = info["minorDouble"]
            md_src = format_source(md["src"], "第 1–4 點", True)
            prog_min_txt = f"且程式相關課程亦須 {md['progMin']} 分（含）以上" if md.get("progMin") else ""
            md_text = (
                f"；外系生申請輔系／雙主修條件：需二年級（含）以上、"
                f"近兩學期不及格科目未達 {md['failLimit']} 科、兩學期班排名前 25%、"
                f"計算機概論 {md['csIntroMin']} 分（含）以上並修過程式相關課程（{prog_min_txt}）（{md_src}）"
            )

        extra_str = f"（補充：{'；'.join(extra_notes)}）" if extra_notes else ""
        records.append((
            full_dept,
            f"【學系轉系與輔雙門檻】{full_dept}（{short_dept}）："
            f"{tr['quotaYear']}學年度轉系預計招收二年級 {tr['quota2']} 名、三年級 {tr['quota3']} 名，"
            f"雙主修應修 {tr['credits']} 學分。轉系審查標準：{tr['standard']}{extra_str}{md_text}。"
        ))

        if "minorDoubleInfo" in info:
            mdi = info["minorDoubleInfo"]
            notes_joined = "\n".join(f"- {n}" for n in mdi["notes"])
            records.append((
                full_dept,
                f"【學系輔系與雙主修說明】{full_dept}（{short_dept}）狀態：{mdi['label']}：\n{notes_joined}"
            ))

        tr_docs_lines = "\n".join(format_doc_item(d) for d in info["docs"]["transfer"])
        records.append((
            full_dept,
            f"【備審資料清單｜轉系】{full_dept}（{short_dept}）轉系應備審查文件：\n{tr_docs_lines}"
        ))

        md_docs_lines = "\n".join(format_doc_item(d) for d in info["docs"]["minorDouble"])
        records.append((
            full_dept,
            f"【備審資料清單｜輔系／雙主修】{full_dept}（{short_dept}）輔系與雙主修應備文件：\n{md_docs_lines}"
        ))

        c_info = info["contact"]
        records.append((
            full_dept,
            f"【官方聯絡資訊】{short_dept}：{c_info['office']}｜"
            f"科系單位：{full_dept}｜電話：{c_info['phone']}｜信箱：{c_info['email']}｜"
            f"網站：{c_info['url']}｜備註：{c_info['note']}"
        ))

    # 4. 各系系訂必修與雙主修應修科目（DEPTS）
    for full_dept, curr in DEPTS.items():
        short_dept = curr["short"]
        dbl = curr["double"]
        elective_txt = f"另修選修 {dbl['elective']} 學分，" if dbl.get("elective") is not None else ""
        must_items = []
        for item in curr["must"]:
            need_txt = f"，需修 {item['need']} 學期" if item["need"] > 1 else ""
            must_items.append(f"{item['n']}（{item['cr']} 學分{need_txt}）")

        records.append((
            full_dept,
            f"【應修科目與學分｜轉系・雙主修】{full_dept}（{short_dept}）"
            f"依據：{curr['basis']}；雙主修規定：{elective_txt}總計應修 {dbl['total']} 學分。"
            f"必修科目清單：{'、'.join(must_items)}。"
        ))

    # 5. 全校共同應備文件（DOCS["common"]）
    common_titles = {
        "transfer": "轉系（全校共同基本文件）",
        "program": "學分學程（全校共同申請文件）",
        "univ": "校學士（全校共同申請文件）",
    }
    for key, label in common_titles.items():
        lines = "\n".join(format_doc_item(d) for d in DOCS["common"][key])
        records.append((
            "全校共用",
            f"【備審資料清單｜{label}】\n{lines}"
        ))

    # 6. 教務處註冊組聯絡資訊
    records.append((
        "教務處註冊組",
        f"【官方聯絡資訊】{REGISTRAR['office']}｜科系單位：教務處註冊組｜"
        f"電話：{REGISTRAR['phone']}｜信箱：{REGISTRAR['email']}｜"
        f"備註：{REGISTRAR['note']}"
    ))

    # 7. 歷年規定（HISTORY）
    for short_dept, blocks in HISTORY.items():
        full_dept = DEPT_RULES[short_dept]["fullName"]
        for b in blocks:
            joined_lines = " ".join(b["lines"])
            records.append((
                full_dept,
                f"【歷年規定】{full_dept}（{short_dept}）{b['title']}：{joined_lines} "
                f"（備註：{HISTORY_NOTE}；來源網址：{b['url']}）"
            ))

    # 8. 學分學程總覽與詳細課程（PROGRAMS）
    prog_summary_lines = []
    for prog in PROGRAMS:
        cr_txt = f"{prog['credits']} 學分" if prog.get("credits") is not None else "學分數依最新公告"
        prog_summary_lines.append(
            f"- {prog['name']}（最低應修：{cr_txt}，版本：{prog['ver']}，網址：{prog['url']}）"
        )
    records.append((
        "全校共用",
        "【學分學程總覽】中央大學115學年度收錄之跨領域學分學程清單：\n" + "\n".join(prog_summary_lines)
    ))

    for prog in PROGRAMS:
        cr_txt = f"{prog['credits']} 學分" if prog.get("credits") is not None else "依最新公告"
        intro_txt = f"說明：{prog['intro']} " if prog.get("intro") else ""
        groups_txt = ""
        if prog.get("groups"):
            group_blocks = []
            for g in prog["groups"]:
                c_list = []
                for course in g["courses"]:
                    code, cname, ccr = course[0], course[1], course[2]
                    remark = f"（{course[3]}）" if len(course) > 3 else ""
                    c_list.append(f"{code} {cname}（{ccr}學分{remark}）")
                group_blocks.append(f"{g['title']}：{'、'.join(c_list)}")
            groups_txt = "課程架構：" + "；".join(group_blocks) + "。"

        records.append((
            "全校共用",
            f"【學分學程細則】{prog['name']}｜應修學分：{cr_txt}｜版本：{prog['ver']}｜"
            f"{intro_txt}{groups_txt}（網址：{prog['url']}）"
        ))

    return records


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    for attempt in range(3):
        try:
            res = client.models.embed_content(
                model="gemini-embedding-001",
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=768),
            )
            return [e.values for e in res.embeddings]
        except Exception as e:
            print(f"Embedding 批次失敗（第 {attempt + 1} 次）：{e}", flush=True)
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    return []


def main():
    records = build_records()
    print(f"共整理 {len(records)} 筆官方規則、應修科目與學分學程資料，準備寫入 Neon...", flush=True)

    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()

    cur.execute("TRUNCATE TABLE transfer_docs RESTART IDENTITY;")

    batch_size = 15
    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        texts = [item[1] for item in batch]
        vectors = get_embeddings_batch(texts)

        for (dept, content), vec in zip(batch, vectors):
            cur.execute(
                """
                INSERT INTO transfer_docs (department, content, embedding)
                VALUES (%s, %s, %s)
                """,
                (dept, content, vec),
            )
        print(f"已完成寫入 {min(i + batch_size, len(records))} / {len(records)} 筆", flush=True)
        time.sleep(0.5)

    conn.commit()
    cur.close()
    conn.close()
    print("全部規則、應修科目、學分學程與聯絡資訊已成功寫入 Neon！", flush=True)


if __name__ == "__main__":
    main()