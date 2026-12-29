# -*- coding: utf-8 -*-
"""从本地知识库 md 文档生成医学知识图谱数据（Cypher 导入脚本）。

图谱结构：
  (:Document)-[:HAS_SECTION]->(:Section)
  (:Disease)-[:DESCRIBED_IN]->(:Document)
  (:Disease)-[:HAS_SYMPTOM]->(:Symptom)
  (:Disease)-[:TREATED_WITH]->(:Drug)
  (:Disease)-[:SEEK_DEPARTMENT]->(:Department)
  (:Disease)-[:LIFESTYLE_ADVICE]->(:Lifestyle)
  (:Drug)-[:DOCUMENTED_IN]->(:Document)
输出：scripts/graph/import_graph.cypher
"""
import json
import re
from pathlib import Path

ROOT = Path(r"D:\medical-agent\backend\data\raw")
OUT = Path(__file__).parent / "graph" / "import_graph.cypher"
OUT.parent.mkdir(parents=True, exist_ok=True)

DISEASES = {
    "高血压": dict(dept="心血管内科",
                 symptoms=["头晕", "头痛", "颈项僵硬", "视物模糊", "胸闷", "鼻出血"],
                 drugs=["氨氯地平", "缬沙坦", "依那普利", "氢氯噻嗪", "美托洛尔"],
                 lifestyle=["限盐（每日<5g）", "减重（BMI<24）", "规律有氧运动", "戒烟限酒", "DASH饮食"],
                 emergency="高血压急症"),
    "2型糖尿病": dict(dept="内分泌科",
                   symptoms=["多饮", "多尿", "多食", "体重下降", "乏力", "视物模糊", "伤口愈合缓慢"],
                   drugs=["二甲双胍"],
                   lifestyle=["控制总热量", "低GI主食", "每周150分钟中等强度运动", "自我血糖监测"],
                   emergency="低血糖昏迷"),
    "血脂异常": dict(dept="心血管内科",
                  symptoms=["多数无症状", "黄色瘤", "角膜环"],
                  drugs=["他汀类药物", "依折麦布"],
                  lifestyle=["限制饱和脂肪", "增加膳食纤维", "规律运动", "控制体重"],
                  emergency=None),
    "高尿酸血症与痛风": dict(dept="风湿免疫科",
                     symptoms=["关节红肿热痛", "第一跖趾关节痛", "痛风石", "泌尿系结石"],
                     drugs=["非布司他", "别嘌醇", "苯溴马隆", "秋水仙碱"],
                     lifestyle=["限制高嘌呤食物", "戒酒", "每日饮水2000ml以上", "控制体重"],
                     emergency="痛风急性发作"),
    "流行性感冒": dict(dept="呼吸内科",
                  symptoms=["高热", "畏寒", "肌肉酸痛", "乏力", "咽痛", "干咳", "头痛"],
                  drugs=["奥司他韦"],
                  lifestyle=["每年接种流感疫苗", "勤洗手", "戴口罩", "居家隔离休息"],
                  emergency="流感重症"),
    "过敏性鼻炎": dict(dept="耳鼻喉科",
                  symptoms=["阵发性喷嚏", "清水样鼻涕", "鼻痒", "鼻塞", "眼痒"],
                  drugs=["氯雷他定", "鼻用糖皮质激素"],
                  lifestyle=["避免接触过敏原", "除螨除尘", "花粉季防护", "生理盐水洗鼻"],
                  emergency=None),
    "缺铁性贫血": dict(dept="血液科",
                  symptoms=["乏力", "面色苍白", "头晕", "心悸", "异食癖", "指甲脆薄"],
                  drugs=["琥珀酸亚铁", "硫酸亚铁"],
                  lifestyle=["增加红肉与动物肝脏", "维生素C促进铁吸收", "避免浓茶咖啡同服"],
                  emergency="重度贫血"),
    "幽门螺杆菌感染": dict(dept="消化内科",
                    symptoms=["上腹隐痛", "腹胀", "反酸", "嗳气", "口臭"],
                    drugs=["奥美拉唑", "阿莫西林", "克拉霉素", "枸橼酸铋钾"],
                    lifestyle=["分餐制与公筷", "餐具定期消毒", "家庭成员同查同治"],
                    emergency="消化道出血"),
    "儿童发热": dict(dept="儿科",
                 symptoms=["体温≥37.3℃", "精神差", "食欲下降", "热性惊厥"],
                 drugs=["对乙酰氨基酚", "布洛芬"],
                 lifestyle=["多饮水", "减少衣物散热", "室温保持24~26℃", "观察精神状态"],
                 emergency="热性惊厥"),
}

DOC_FILE = {}
for p in list((ROOT / "diseases").glob("*.md")) + list((ROOT / "drugs").glob("*.md")) + list((ROOT / "lifestyle").glob("*.md")):
    DOC_FILE[p.stem] = p

DOC_FILE_OF = {
    "高血压": "高血压诊疗与生活方式干预要点",
    "2型糖尿病": "2型糖尿病管理要点",
    "血脂异常": "血脂异常与降脂治疗要点",
    "高尿酸血症与痛风": "高尿酸血症与痛风管理要点",
    "流行性感冒": "流行性感冒诊疗要点",
    "过敏性鼻炎": "过敏性鼻炎诊治要点",
    "缺铁性贫血": "缺铁性贫血诊治要点",
    "幽门螺杆菌感染": "幽门螺杆菌感染根除要点",
    "儿童发热": "儿童发热处理要点",
}

DRUG_DOC = {
    "阿莫西林": "阿莫西林胶囊用药说明",
    "奥美拉唑": "奥美拉唑肠溶胶囊用药说明",
    "布洛芬": "布洛芬缓释胶囊用药说明",
    "对乙酰氨基酚": "对乙酰氨基酚片用药说明",
    "二甲双胍": "二甲双胍片用药说明",
    "氯雷他定": "氯雷他定片用药说明",
}

CATEGORY = {"diseases": "疾病", "drugs": "药品", "lifestyle": "健康指南"}


def q(s):
    return json.dumps(str(s), ensure_ascii=False)


def parse_doc(p: Path):
    text = p.read_text(encoding="utf-8")
    lines = text.splitlines()
    meta = {}
    for ln in lines[:8]:
        m = re.match(r"^(发布|内容依据|声明)[:：]\s*(.+)$", ln.strip())
        if m:
            meta[m.group(1)] = m.group(2).strip()
    sections, cur = [], None
    for ln in lines:
        if ln.startswith("## "):
            cur = {"title": ln[3:].strip(), "lines": []}
            sections.append(cur)
        elif cur is not None and ln.strip():
            cur["lines"].append(ln.strip())
    for s in sections:
        s["chars"] = sum(len(x) for x in s["lines"])
    return meta, sections


stmts = ["// 医学知识库问答智能体 · 知识图谱导入脚本", "MATCH (n) DETACH DELETE n;"]
doc_titles = []
for cat in ("diseases", "drugs", "lifestyle"):
    for p in sorted((ROOT / cat).glob("*.md")):
        title = p.stem
        meta, sections = parse_doc(p)
        doc_titles.append(title)
        stmts.append(
            f"MERGE (d:Document {{title:{q(title)}}}) "
            f"SET d.category={q(CATEGORY[cat])}, d.publish={q(meta.get('发布',''))}, "
            f"d.source={q(meta.get('内容依据',''))}, d.sections={len(sections)}, "
            f"d.chars={sum(s['chars'] for s in sections)};"
        )
        for i, s in enumerate(sections, 1):
            stmts.append(
                f"MERGE (sec:Section {{doc:{q(title)}, idx:{i}}}) "
                f"SET sec.title={q(s['title'])}, sec.chars={s['chars']};"
            )
            stmts.append(
                f"MATCH (d:Document {{title:{q(title)}}}), (sec:Section {{doc:{q(title)}, idx:{i}}}) "
                f"MERGE (d)-[:HAS_SECTION]->(sec);"
            )

for disease, info in DISEASES.items():
    doc = DOC_FILE_OF[disease]
    stmts.append(
        f"MERGE (x:Disease {{name:{q(disease)}}}) SET x.department={q(info['dept'])}, "
        f"x.emergency={q(info['emergency'] or '')}, x.risk={q('需警惕：' + info['emergency'] if info['emergency'] else '无急症标记')};"
    )
    stmts.append(f"MATCH (x:Disease {{name:{q(disease)}}}), (d:Document {{title:{q(doc)}}}) MERGE (x)-[:DESCRIBED_IN]->(d);")
    stmts.append(f"MERGE (dp:Department {{name:{q(info['dept'])}}});")
    stmts.append(f"MATCH (x:Disease {{name:{q(disease)}}}), (dp:Department {{name:{q(info['dept'])}}}) MERGE (x)-[:SEEK_DEPARTMENT]->(dp);")
    for sym in info["symptoms"]:
        stmts.append(f"MERGE (s:Symptom {{name:{q(sym)}}});")
        stmts.append(f"MATCH (x:Disease {{name:{q(disease)}}}), (s:Symptom {{name:{q(sym)}}}) MERGE (x)-[:HAS_SYMPTOM]->(s);")
    for drug in info["drugs"]:
        stmts.append(f"MERGE (m:Drug {{name:{q(drug)}}});")
        stmts.append(
            f"MATCH (x:Disease {{name:{q(disease)}}}), (m:Drug {{name:{q(drug)}}}) "
            f"MERGE (x)-[:TREATED_WITH {{evidence:{q(doc)}}}]->(m);"
        )
        if drug in DRUG_DOC:
            stmts.append(
                f"MATCH (m:Drug {{name:{q(drug)}}}), (d:Document {{title:{q(DRUG_DOC[drug])}}}) "
                f"MERGE (m)-[:DOCUMENTED_IN]->(d);"
            )
    for lf in info["lifestyle"]:
        stmts.append(f"MERGE (l:Lifestyle {{name:{q(lf)}}});")
        stmts.append(f"MATCH (x:Disease {{name:{q(disease)}}}), (l:Lifestyle {{name:{q(lf)}}}) MERGE (x)-[:LIFESTYLE_ADVICE]->(l);")

stmts.append("MATCH (m:Drug) WHERE NOT (m)<-[:DOCUMENTED_IN]-() RETURN count(m);")
OUT.write_text("\n".join(stmts), encoding="utf-8")
print("生成:", OUT, "语句数:", len(stmts))
print("文档:", len(doc_titles), "疾病:", len(DISEASES))