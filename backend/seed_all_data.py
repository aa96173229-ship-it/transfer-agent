import os
import time
import psycopg2
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

META = {
    "dataUpdated": "2026-12-01",
    "scope": "資訊管理學系學生 → 資訊工程、電機工程、數學系",
}

SRC = {
    "transfer": {
        "short": "轉系辦法",
        "name": "國立中央大學學生轉系、所、組、學程辦法",
        "version": "110.07.08 教育部備查版",
        "url": "https://pdc.adm.ncu.edu.tw/static/file/19/1019/img/340/191000427.pdf",
    },
    "transferOld": {
        "short": "轉系辦法（舊版）",
        "name": "國立中央大學學生轉系、所、組、學程辦法",
        "version": "96.08 備查版片段（舊版）",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule98/5_1.pdf",
    },
    "transferNotice": {
        "short": "114學年度轉系公告",
        "name": "國立中央大學教務處公告 114學年度學生轉系所事宜",
        "version": "114.03.26 中大教註字第1141100155號",
        "url": "https://pdc.adm.ncu.edu.tw/postM/post/reg/1140331_1.pdf",
    },
    "minor": {
        "short": "全校輔系辦法",
        "name": "國立中央大學學生修讀輔系、輔學程辦法",
        "version": "114.06.18 教務會議通過",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule114/7-0-1.pdf",
    },
    "double": {
        "short": "全校雙主修辦法",
        "name": "國立中央大學學生修讀雙主修辦法",
        "version": "109.07.27 備查版（現行 114/115 版未取得）",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule112/6-0-1.pdf",
    },
    "doubleCredits": {
        "short": "雙主修應修學分表",
        "name": "雙主修應修學分一覽表",
        "version": "114學年度",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule114/6-1-1.pdf",
    },
    "calendar": {
        "short": "115學年度校曆",
        "name": "國立中央大學115學年度行事曆",
        "version": "115學年度",
        "url": "https://pdc.adm.ncu.edu.tw/",
    },
    "csie": {
        "short": "資工系外系生辦法",
        "name": "資訊工程學系規定外系生申請輔系、雙主修作業辦法",
        "version": "113.1.10 系務會議通過",
        "url": "https://www.csie.ncu.edu.tw/file/30f0f82ea39467c729a93c3ec28e2b9b",
    },
    "program": {
        "short": "學分學程辦法",
        "name": "國立中央大學學生修讀學分學程辦法",
        "version": "106.01.11 修正版",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule112/9.pdf",
    },
    "programOld": {
        "short": "學分學程辦法（舊版）",
        "name": "國立中央大學學生修讀學分學程辦法",
        "version": "96.05.09 修正版（舊版）",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule100/9.pdf",
    },
    "programSet": {
        "short": "學程設置準則",
        "name": "國立中央大學學位學程暨學分學程設置準則",
        "version": "104.04.28 校務會議修正版",
        "url": "https://pdc.adm.ncu.edu.tw/Course/rule/rule_D17.pdf",
    },
    "univ": {
        "short": "校學士修業辦法",
        "name": "國立中央大學校學士學位修業辦法",
        "version": "114.06.18 教務會議通過",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule114/38.pdf",
    },
    "univSet": {
        "short": "校學士設置準則",
        "name": "國立中央大學校學士學位設置準則",
        "version": "114.07.10 教育部備查版",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule114/37.pdf",
    },
    "univSet113": {
        "short": "校學士設置準則（114.02 版）",
        "name": "國立中央大學校學士學位設置準則",
        "version": "114.02.05 備查版片段",
        "url": "https://pdc.adm.ncu.edu.tw/rule/rule113/new_1.pdf",
    },
}

PATH_NAMES = {
    "transfer": "轉系",
    "minor": "輔系",
    "double": "雙主修",
    "program": "學分學程",
    "univ": "校學士",
}

PATHS = [
    {"id": "transfer", "name": "轉系", "blurb": "轉到目標系，原系身分結束"},
    {"id": "minor", "name": "輔系", "blurb": "保留本系，另修目標系輔系課程"},
    {"id": "double", "name": "雙主修", "blurb": "保留本系，同時完成兩個主修"},
    {"id": "program", "name": "學分學程", "blurb": "修一組跨領域課程，取得學分證明"},
    {"id": "univ", "name": "校學士", "blurb": "自行規劃跨領域課程，取得校學士學位"},
]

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
        "id": "t4", "paths": ["transfer"], "src": "transferNotice", "article": "公告 說明一、二", "verified": True,
        "text": "114學年度申請期間為 114/5/1 上午8:30 至 5/14 下午5:00，向註冊組提出，逾期不受理；限申請一系，違反者取消申請或錄取資格。每學年日期以教務處公告為準。",
        "keywords": ["時間", "期限", "何時", "申請時間", "轉系", "日期", "5月"],
    },
    {
        "id": "t5", "paths": ["transfer"], "src": "transferNotice", "article": "公告 三（名額表）", "verified": True,
        "text": "114學年度預計招收名額（二年級／三年級／四年級）：資管 5/0/0、資工 10/0/0、電機 19/0/0、通訊 8/0/0、數學科學組 7/0/0、計算與資料科學組 7/0/0。名額以當年度公告為準。",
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
        "id": "t8", "paths": ["transfer"], "src": "transferNotice", "article": "公告（各系標準）", "verified": False,
        "text": "（摘要）資工：須修過計算機概論與微積分各一學期並另修程式相關課程，歷年平均班排名 50% + 審查資料 50%；電機：普通物理與微積分各一學期且 ≥60 分；數學：外系轉入二年級須修微積分上下學期。細節以當年公告為準。",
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
        "id": "d1", "paths": ["double"], "src": "double", "article": "第二條", "verified": True,
        "text": "自第二學年起至修業年限最後一年第一學期止，得申請修讀性質不同學系的雙主修。（109 備查版；現行版未取得，需核對）",
        "keywords": ["雙主修", "申請時間", "何時", "期限", "時間", "年級"],
    },
    {
        "id": "d2", "paths": ["double"], "src": "doubleCredits", "article": "114學年度學分表", "verified": False,
        "text": "（摘要）雙主修應修學分，114學年度：資工 58+21=79、電機 58+27=85、通訊 73+9=82、資管 75、數學科學組 70、計算與資料科學組 74。需核對 115 學年度版。",
        "keywords": ["雙主修", "學分", "幾學分", "資工", "電機", "數學", "應修"],
    },
    {
        "id": "d3", "paths": ["minor", "double", "program"], "src": "calendar", "article": "115學年度校曆", "verified": False,
        "text": "（摘要）115學年度第1學期輔系、雙主修、學分學程資格審核申請 9/3–9/18（依各系所公告）；第2學期申請 2027/2/1–2/26；轉系與校學士計畫申請 2027/5/1–5/14。",
        "keywords": ["校曆", "時間", "期限", "何時", "日期", "輔系", "雙主修", "學程", "申請時間"],
    },
    # ---------- 資工系 輔系／雙主修 ----------
    {
        "id": "c1", "dept": "資訊工程學系", "paths": ["minor", "double"], "src": "csie", "article": "第 1 點", "verified": True,
        "text": "資訊工程學系外系生申請輔系、雙主修：適用對象為本校其他學系大學部二年級（含）以上的在學學生。",
        "keywords": ["資工", "輔系", "雙主修", "年級", "對象"],
    },
    {
        "id": "c2", "dept": "資訊工程學系", "paths": ["minor", "double"], "src": "csie", "article": "第 2 點", "verified": True,
        "text": "資訊工程學系外系生申請輔系、雙主修：近兩學期不及格科目須未達二科，且兩學期的名次都要在全班前四分之一以內。申請時拿不到名次證明可先收件、事後補件，補件後不符則申請無效。",
        "keywords": ["資工", "輔系", "雙主修", "名次", "不及格", "成績", "條件"],
    },
    {
        "id": "c3", "dept": "資訊工程學系", "paths": ["minor", "double"], "src": "csie", "article": "第 3 點", "verified": True,
        "text": "資訊工程學系外系生申請輔系、雙主修：須修過計算機概論且成績 80 分（含）以上，另需修過程式相關課程（如計算機實習、Python、程式設計），是否符合由系上認定。",
        "keywords": ["資工", "計算機概論", "計概", "程式", "80", "條件", "輔系", "雙主修"],
    },
    {
        "id": "c4", "dept": "資訊工程學系", "paths": ["minor", "double"], "src": "csie", "article": "第 4 點", "verified": True,
        "text": "資訊工程學系外系生申請輔系、雙主修：符合條件者須於當學期向系上申請，經系上會議審查通過，才能從當學期起成為輔系或雙主修。",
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
        "id": "x2", "dept": "資訊工程學系", "paths": ["transfer"], "src": "transferNotice", "article": "公告（資工系標準）", "verified": False,
        "text": "（摘要）資工系轉系審查資料：成績單、資工相關具體成果（程式競賽、獎狀、專題、作品等）、英文能力證明及其他有助審查資料，頁數限制十頁以內。",
        "keywords": ["資工", "備審", "備審資料", "審查資料", "作品", "英文", "成果", "頁數", "準備", "轉系"],
    },
    {
        "id": "x3", "dept": "電機工程學系", "paths": ["transfer"], "src": "transferNotice", "article": "公告（電機系標準）", "verified": False,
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
            "quota2": 10, "quota3": 0, "quotaYear": "114", "credits": 79,
            "standard": "須修過計算機概論與微積分各一學期並另修程式相關課程；班排名 50% + 審查資料 50%（摘要，成績門檻 80 分）",
        },
    },
    "電機系": {
        "covered": False,
        "fullName": "電機工程學系",
        "docs": {
            "transfer": [
                {"t": "個人資料（含成績單及其他有助審查資料）", "note": "公告僅列此一項，未另列文件清單（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
                {"t": "普通物理、微積分的成績證明", "note": "資格：各至少一學期且成績達 60 分以上；成績單即可佐證（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
                {"t": "原系班級名次證明", "note": "資格要求歷學年平均成績班排名前 50%（摘要）。", "src": "transferNotice", "article": "公告（電機系標準）", "verified": False, "kind": "official"},
            ],
            "minorDouble": [
                {"t": "尚未找到電機系對外系生輔系／雙主修的文件規定", "note": "請洽系辦詢問，不猜測。", "kind": "unknown"},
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
            "quota2": 19, "quota3": 0, "quotaYear": "114", "credits": 85,
            "standard": "普通物理與微積分各至少一學期且 ≥60 分；班排名 60% + 審查 40%（摘要）",
        },
    },
    "數學系": {
        "covered": False,
        "fullName": "數學系",
        "docs": {
            "transfer": [
                {"t": "系所規定文件（公告未列明）", "note": "數學系由系上審查成績及相關資料；公告未列明應繳文件，請洽系辦確認（摘要）。", "src": "transferNotice", "article": "公告（數學系標準）", "verified": False, "kind": "unknown"},
                {"t": "微積分上下學期的成績證明", "note": "外系轉二年級須修微積分上下學期且上學期及格（摘要）；成績單即可佐證。", "src": "transferNotice", "article": "公告（數學系標準）", "verified": False, "kind": "official"},
            ],
            "minorDouble": [
                {"t": "尚未找到數學系對外系生輔系／雙主修的文件規定", "note": "請洽系辦詢問，不猜測。", "kind": "unknown"},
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
            "quota2": 7, "quota3": 0, "quotaYear": "114", "credits": 70,
            "standard": "外系轉入二年級須修微積分上下學期且上學期及格（摘要；數學科學組／計算與資料科學組各 7 名）",
        },
    },
}

DOCS_COMMON = {
    "transfer": [
        {"t": "轉系所申請表（需家長或監護人簽章）", "note": "向註冊組洽取，或到教務處網站下載。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
        {"t": "歷年成績單", "note": "與申請表一併送交。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
        {"t": "轉入系、轉出系（原系）核章", "note": "申請表須先送轉入、轉出系所核章，再於期限內繳回註冊組。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
        {"t": "轉入系規定的審查資料", "note": "系所規定文件請送轉入系所，內容見各系規定。", "src": "transferNotice", "article": "公告 說明二(2)", "verified": True, "kind": "official"},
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
}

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

HISTORY = {
    "資工系": [
        {
            "year": "115", "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "各系名額與審查標準表已列於教務章則彙編 115 學年度頁面，本表尚未逐系核對，請以該頁 PDF 為準。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
        {
            "year": "114", "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 10 人、三年級 0 人。",
                "資格：須修習（含當學期）計算機概論及微積分各一學期，成績均須 80 分以上。",
                "審查：歷年平均成績班級名次 50% + 審查資料 50%；審查資料頁數限 10 頁內。",
                "雙主修應修 79 學分（必修 58 + 選修 21）。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
    ],
    "電機系": [
        {
            "year": "115", "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "各系名額與審查標準表請見教務章則彙編 115 學年度頁面。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
        {
            "year": "114", "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 19 人、三年級 0 人。",
                "資格（轉二年級）：普通物理與微積分各至少一學期，成績 60 分以上；歷學年班級名次須在前 50%。",
                "審查：歷學年班級名次 60% + 審查成績 40%；經系招生委員會審查後送校轉系審查委員會。",
                "雙主修應修 85 學分（必修 58 + 選修 27）。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
    ],
    "數學系": [
        {
            "year": "115", "title": "115 學年度（2026 年 5 月申請）",
            "lines": [
                "校級時程：申請 2026/5/4–5/14，放榜 2026/7/30。",
                "各系名額與審查標準表請見教務章則彙編 115 學年度頁面。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
        {
            "year": "114", "title": "114 學年度公告",
            "lines": [
                "招收名額：二年級 7 人、三年級 0 人。",
                "資格（外系轉二年級）：修習微積分上下學期，且上學期須及格。",
                "審查：系方審查成績及相關資料，擇優錄取。",
                "雙主修應修學分：數學科學組 70、計算與資料科學組 74。",
            ],
            "url": "https://pdc.adm.ncu.edu.tw/p/412-1019-2330.php?Lang=zh-tw",
        },
    ],
}


def format_source(src_key: str, article: str = "", verified: bool = True) -> str:
    if not src_key or src_key not in SRC:
        return ""
    s = SRC[src_key]
    status_label = "已核對官方原文" if verified else "依公告摘要"
    art_part = f"・{article}" if article else ""
    raw_url = s.get("url", "")
    url_part = f"，網址：{raw_url}" if (raw_url and not raw_url.lower().endswith(".pdf")) else ""
    return (
        f"出處：{s['short']}{art_part}（{s['name']}，版本：{s['version']}，"
        f"狀態：{status_label}{url_part}）"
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


def build_records():
    records = []

    # 1. 路徑總覽與資料範圍
    paths_desc = "；".join(f"{p['name']}（{p['blurb']}）" for p in PATHS)
    records.append((
        "全校共用",
        f"【申請路徑總覽】資料更新日期：{META['dataUpdated']}，適用範圍：{META['scope']}。"
        f"可選跨領域與轉系路徑包含：{paths_desc}。"
    ))

    # 2. 逐條法規與公告條文（RULES）
    for r in RULES:
        dept = r.get("dept", "全校共用")
        path_labels = "、".join(PATH_NAMES.get(p, p) for p in r["paths"])
        src_info = format_source(r["src"], r["article"], r["verified"])
        kw_str = "、".join(r.get("keywords", []))
        content = (
            f"【法規條文｜{path_labels}】適用單位：{dept}｜"
            f"內容：{r['text']}｜{src_info}｜關鍵字：{kw_str}"
        )
        records.append((dept, content))

    # 3. 各系細則（DEPT_RULES：資格、備審文件清單、系辦聯絡資訊）
    for short_dept, info in DEPT_RULES.items():
        full_dept = info["fullName"]
        tr = info["transfer"]

        # 3-1 轉系與輔雙門檻
        md_text = ""
        if "minorDouble" in info:
            md = info["minorDouble"]
            md_src = format_source(md["src"], "第 1–4 點", True)
            md_text = (
                f"；外系生申請輔系／雙主修條件：需二年級（含）以上、"
                f"近兩學期不及格科目未達 {md['failLimit']} 科、兩學期班排名前 25%、"
                f"計算機概論 {md['csIntroMin']} 分（含）以上並修過程式相關課程（{md_src}）"
            )

        records.append((
            full_dept,
            f"【學系轉系與輔雙門檻】{full_dept}（{short_dept}）："
            f"{tr['quotaYear']}學年度轉系預計招收二年級 {tr['quota2']} 名、三年級 {tr['quota3']} 名，"
            f"雙主修應修 {tr['credits']} 學分。轉系審查標準：{tr['standard']}{md_text}。"
        ))

        # 3-2 轉系備審資料清單
        tr_docs_lines = "\n".join(format_doc_item(d) for d in info["docs"]["transfer"])
        records.append((
            full_dept,
            f"【備審資料清單｜轉系】{full_dept}（{short_dept}）轉系應備審查文件：\n{tr_docs_lines}"
        ))

        # 3-3 輔系／雙主修備審資料清單
        md_docs_lines = "\n".join(format_doc_item(d) for d in info["docs"]["minorDouble"])
        records.append((
            full_dept,
            f"【備審資料清單｜輔系／雙主修】{full_dept}（{short_dept}）輔系與雙主修應備文件：\n{md_docs_lines}"
        ))

        # 3-4 系辦聯絡資訊
        c = info["contact"]
        records.append((
            full_dept,
            f"【官方聯絡資訊】{short_dept}：{c['office']}｜"
            f"科系單位：{full_dept}｜電話：{c['phone']}｜信箱：{c['email']}｜"
            f"網站：{c['url']}｜備註：{c['note']}"
        ))

    # 4. 全校共同應備文件（DOCS_COMMON）
    common_titles = {
        "transfer": "轉系（全校共同基本文件）",
        "program": "學分學程（全校共同申請文件）",
        "univ": "校學士（全校共同申請文件）",
    }
    for key, label in common_titles.items():
        lines = "\n".join(format_doc_item(d) for d in DOCS_COMMON[key])
        records.append((
            "全校共用",
            f"【備審資料清單｜{label}】\n{lines}"
        ))

    # 5. 教務處註冊組聯絡資訊
    records.append((
        "教務處註冊組",
        f"【官方聯絡資訊】{REGISTRAR['office']}｜科系單位：教務處註冊組｜"
        f"電話：{REGISTRAR['phone']}｜信箱：{REGISTRAR['email']}｜"
        f"備註：{REGISTRAR['note']}"
    ))

    # 6. 歷年規定（HISTORY）
    for short_dept, blocks in HISTORY.items():
        full_dept = DEPT_RULES[short_dept]["fullName"]
        for b in blocks:
            joined_lines = " ".join(b["lines"])
            records.append((
                full_dept,
                f"【歷年規定】{full_dept}（{short_dept}）{b['title']}：{joined_lines} "
                f"（備註：{HISTORY_NOTE}；來源網址：{b['url']}）"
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
    print(f"共整理 {len(records)} 筆官方規則與聯絡資料，準備產生向量並寫入 Neon...", flush=True)

    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()

    # 清空舊測試資料並重置流水號，確保資料庫內容完全乾淨一致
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
    print("全部規則、備審清單、歷年規定與聯絡資訊已成功寫入 Neon！", flush=True)


if __name__ == "__main__":
    main()