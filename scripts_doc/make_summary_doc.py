# -*- coding: utf-8 -*-
"""生成课程设计总结与答辩提纲（Word）。"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r'D:\medical-agent\医学知识库问答智能体-课程设计总结与答辩提纲.docx'

doc = Document()

# ---------- 页面 ----------
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
for attr in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
    setattr(sec, attr, Cm(2.5))


def style_run(run, cn, en, size, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:ascii'), en)
    rFonts.set(qn('w:hAnsi'), en)
    rFonts.set(qn('w:eastAsia'), cn)


# ---------- 样式 ----------
normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(10.5)
rPr = normal.element.get_or_add_rPr()
rFonts = rPr.find(qn('w:rFonts'))
if rFonts is None:
    rFonts = OxmlElement('w:rFonts')
    rPr.append(rFonts)
rFonts.set(qn('w:eastAsia'), '宋体')
npf = normal.paragraph_format
npf.line_spacing = 1.5
npf.space_before = Pt(0)
npf.space_after = Pt(0)
npf.first_line_indent = Pt(21)
npf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

title_style = doc.styles['Title']
title_style.font.name = 'Times New Roman'
title_style.font.size = Pt(18)
title_style.font.bold = True
title_style.font.color.rgb = RGBColor(0, 0, 0)
trPr = title_style.element.get_or_add_rPr()
trFonts = trPr.find(qn('w:rFonts'))
if trFonts is None:
    trFonts = OxmlElement('w:rFonts')
    trPr.append(trFonts)
trFonts.set(qn('w:eastAsia'), '黑体')
title_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
title_style.paragraph_format.first_line_indent = Pt(0)
title_style.paragraph_format.space_after = Pt(18)

for lvl, size, before, after in ((1, 12, 12, 6), (2, 10.5, 6, 3), (3, 10.5, 6, 3)):
    st = doc.styles['Heading %d' % lvl]
    st.font.name = 'Times New Roman'
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.italic = False
    st.font.color.rgb = RGBColor(0, 0, 0)
    srPr = st.element.get_or_add_rPr()
    sFonts = srPr.find(qn('w:rFonts'))
    if sFonts is None:
        sFonts = OxmlElement('w:rFonts')
        srPr.append(sFonts)
    sFonts.set(qn('w:eastAsia'), '黑体')
    pf = st.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT


def h(level, text):
    para = doc.add_heading(text, level=level)
    para.paragraph_format.first_line_indent = Pt(0)
    for run in para.runs:
        style_run(run, '黑体', 'Times New Roman', {1: 12, 2: 10.5, 3: 10.5}[level], True)
    return para


def p(text, indent=True):
    para = doc.add_paragraph()
    para.paragraph_format.first_line_indent = Pt(21 if indent else 0)
    run = para.add_run(text)
    style_run(run, '宋体', 'Times New Roman', 10.5)
    return para


def caption(text):
    para = doc.add_paragraph()
    para.paragraph_format.first_line_indent = Pt(0)
    para.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(6)
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(text)
    style_run(run, '黑体', 'Times New Roman', 9, True)


def set_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    try:
        borders = tblPr.get_or_add_tblBorders()
    except AttributeError:
        borders = OxmlElement('w:tblBorders')
        tblPr.append(borders)
    for child in list(borders):
        borders.remove(child)
    for edge, sz in (('top', 8), ('bottom', 8), ('insideH', 4)):
        el = OxmlElement('w:%s' % edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), '000000')
        borders.append(el)
    for edge in ('left', 'right', 'insideV'):
        el = OxmlElement('w:%s' % edge)
        el.set(qn('w:val'), 'none')
        el.set(qn('w:sz'), '0')
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), 'auto')
        borders.append(el)


def cell_text(cell, text, align):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    para = cell.paragraphs[0]
    pf = para.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(0)
    pf.right_indent = Pt(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    if align == 'c':
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == 'r':
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = para.add_run(text)
    style_run(run, '宋体', 'Times New Roman', 9)


def table(cap, headers, rows, widths, aligns=None):
    caption(cap)
    aligns = aligns or (['c'] + ['l'] * (len(headers) - 1))
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_borders(tbl)

    hdr = tbl.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:cantSplit'))
    trPr.append(OxmlElement('w:tblHeader'))
    for i, text in enumerate(headers):
        cell_text(hdr.cells[i], text, 'c')

    for row in rows:
        cells = tbl.add_row().cells
        trPr = tbl.rows[-1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement('w:cantSplit'))
        for i, text in enumerate(row):
            cell_text(cells[i], text, aligns[i])

    for i, w in enumerate(widths):
        tbl.columns[i].width = Cm(w)
        for row in tbl.rows:
            row.cells[i].width = Cm(w)
    return tbl


# ---------- 封面 ----------
tp = doc.add_paragraph(style='Title')
tr = tp.add_run('医学知识库问答智能体')
style_run(tr, '黑体', 'Times New Roman', 18, True)

sp = doc.add_paragraph()
sp.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
sp.paragraph_format.first_line_indent = Pt(0)
sp.paragraph_format.space_after = Pt(12)
sr = sp.add_run('课程设计总结与答辩提纲')
style_run(sr, '楷体', 'Times New Roman', 12)

info = [
    ('系统现状', '前端 http://localhost:5173，后端 http://127.0.0.1:8000'),
    ('知识库', '18 篇文档，137 个索引片段'),
    ('生成模型', 'deepseek-ai/DeepSeek-V4.1-Flash'),
    ('向量模型', 'BAAI/bge-m3（1024 维，免费）'),
]
table('表 1  系统基本信息', ['项目', '内容'], [[k, v] for k, v in info], [3.4, 12.0], ['c', 'l'])

p('本文档总结医学知识库问答智能体的设计与实现过程，并给出课程设计答辩的页面规划。文中数据取自本项目运行记录，包括检索阈值扫描、混合检索对比、生成模型对比和端到端问答结果，可直接用于答辩陈述与报告撰写。')

# ---------- 目录 ----------
doc.add_section(WD_SECTION.NEW_PAGE)
toc_head = doc.add_paragraph()
toc_head.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
toc_head.paragraph_format.first_line_indent = Pt(0)
toc_head.paragraph_format.space_after = Pt(12)
thr = toc_head.add_run('目　录')
style_run(thr, '黑体', 'Times New Roman', 14, True)

toc_p = doc.add_paragraph()
toc_p.paragraph_format.first_line_indent = Pt(0)
toc_p.paragraph_format.line_spacing = 1.0
run = toc_p.add_run()
fld_begin = OxmlElement('w:fldChar')
fld_begin.set(qn('w:fldCharType'), 'begin')
instr = OxmlElement('w:instrText')
instr.set(qn('xml:space'), 'preserve')
instr.text = ' TOC \\o "1-2" \\h \\z \\u '
fld_sep = OxmlElement('w:fldChar')
fld_sep.set(qn('w:fldCharType'), 'separate')
fld_t = OxmlElement('w:t')
fld_t.text = '目录域：在 Word 中选中后按 F9 更新'
fld_end = OxmlElement('w:fldChar')
fld_end.set(qn('w:fldCharType'), 'end')
for el in (fld_begin, instr, fld_sep, fld_t, fld_end):
    run._r.append(el)

# ---------- 正文 ----------
doc.add_section(WD_SECTION.NEW_PAGE)

h(1, '1  项目概况')

h(2, '1.1  选题与定位')
p('本项目实现一个回答常见用药与慢性病问题的问答系统。用户用自然语言提问，系统先在本机医学资料中检索相关段落，再把段落编号后交给大模型组织答案，答案中的每个结论都标注来源编号；资料中没有依据时，系统明确回答未收录，而不是凭模型记忆作答。')
p('定位是课程设计，不追求产品化。取舍原则是每个技术选择都能说清依据、每次改进都能拿出前后对比数据，因此项目里保留了阈值扫描、模型对比与问题排查记录，这些材料同时构成答辩的事实基础。')

h(2, '1.2  约束条件')
p('成本约束：要求全程使用免费或按量计费的服务，单次问答成本控制在 0.01 元以内。向量化选用免费的 BAAI/bge-m3，生成模型选用按量计费的轻量版本，实际单次成本低于 0.003 元。')
p('数据约束：不引入关系型数据库，不做登录，不保存历史会话。多轮对话的上下文由前端随请求携带最近三轮，服务端不落库；知识库文件、切块和向量都留在本机，不整体托管到第三方平台。')
p('合规约束：知识库只使用公开的指南与说明书要点，不接入真实病历或患者信息。这一条也决定了系统不能在答案里给出个体化诊断，所有回答都附带“不构成医疗建议”的声明。')

h(2, '1.3  交付形态')
p('系统由三部分组成：Vue3 单页前端、FastAPI 后端、本地索引文件。后端提供四个接口：健康检查、非流式问答、流式问答和索引重建。知识库当前收录药品说明书要点 6 篇、疾病管理要点 9 篇、生活方式与合理用药 3 篇，切分为 137 个片段。')

h(1, '2  方案比较与选型')

h(2, '2.1  三条可选路线')
p('做一个医学问答系统，常见做法有三条：直接使用全托管知识库平台、微调一个领域模型、做检索增强生成。三者的差别不在效果上限，而在可控性与可解释性，对课程设计场景尤其如此。')
table('表 2  三种技术路线对比',
      ['路线', '做法', '优点', '主要问题', '结论'],
      [['全托管平台', '把文档上传到 Dify、百炼一类平台，由其完成切块、检索与生成',
        '几乎零代码，界面完善', '核心逻辑封装在平台内，答辩时难以说明实现细节；知识库需上传到第三方', '不采用'],
       ['微调模型', '用医学语料继续训练一个开源模型，把知识写进权重',
        '推理时不依赖外部检索', '需要标注数据与算力；知识更新必须重训；无法给出来源，容易编造', '不采用'],
       ['检索增强生成', '文档留在本地，检索相关段落后拼进提示词再生成',
        '知识可随时替换；答案可溯源；成本低；每步可观测', '检索质量决定上限，需要调参与评估', '采用']],
      [2.2, 4.6, 3.2, 4.4, 1.4], ['c', 'l', 'l', 'l', 'c'])

h(2, '2.2  半本地检索增强的含义')
p('所谓半本地，指文档解析、切块、向量存储、关键词索引全部在本机完成，只有向量化和文本生成两次调用走云端接口。这样做不需要显卡，也不必把整库文档交给第三方托管，代价是依赖网络：接口空闲时首个字约 2.3 秒返回，接口拥堵时实测可延迟到 61 秒，甚至 120 秒超时。这一事实在第 6 节作为局限如实说明。')

h(2, '2.3  组件选型')
p('各层选型以“够用、可解释、不引入额外依赖”为准，具体见表 3。其中向量库原本计划使用 Chroma，实际运行环境未安装该包，代码自动降级为本地矩阵实现，接口保持不变。')
table('表 3  组件选型与理由',
      ['层次', '选型', '理由'],
      [['前端', 'Vue3 + Vite', '组件化、热更新快，构建产物是静态文件，便于本地演示'],
       ['后端', 'FastAPI', '自动生成接口文档，流式响应写法简洁，便于逐段排查'],
       ['向量化', 'BAAI/bge-m3', '中文语义表现稳定，1024 维，免费额度足够课设规模'],
       ['向量存储', '本地矩阵（numpy）', '百余片段的点积检索在毫秒级，省去数据库依赖；保留 Chroma 适配层'],
       ['关键词检索', '自实现 BM25，字二元切分', '无需分词器；避免单字切分带来的过度召回'],
       ['生成', 'DeepSeek-V4.1-Flash', '在同一批问题上比对照模型快近一倍，输出结构完整，见 4.3']],
      [2.4, 4.6, 8.8], ['c', 'l', 'l'])

h(1, '3  系统设计与实现')

h(2, '3.1  总体架构')
p('系统分三层。浏览器端负责输入、会话状态与答案渲染；后端负责检索与生成；本地索引文件保存片段文本、元数据和向量矩阵。请求链路为六步：接收问题、必要时结合历史改写、口语词归一、向量召回与关键词召回、融合过滤、组装提示词并流式生成。')
p('前端不连接任何数据库，只调用后端接口；后端不保存会话，不写数据库，重建索引时直接覆盖本地索引文件。这一结构使整个系统只有两个进程和三个索引文件，便于在答辩现场演示与排错。')

h(2, '3.2  文档解析与切块')
p('解析按格式分流：PDF 逐页提取并记录页码，Markdown 与纯文本按标题分节并记录章节名，Word 按段落提取。切块长度为 500 字，相邻块重叠 100 字，避免结论被切断。')
p('这里有一个影响召回的关键处理：入库时把“《文档标题》· 章节名”拼到片段正文之前。药名往往只出现在标题里，若不拼接，正文中只有“用法用量”的片段永远匹配不到“阿莫西林”这个词。拼接之后，标题级信息同时参与向量与关键词两路召回。')

h(2, '3.3  向量化与索引维护')
p('向量化按 16 条一批调用接口，索引保存为两个文件：一个记录片段文本与元数据，一个保存向量矩阵。服务启动时载入内存，检索时做矩阵点积并按相似度排序。')
p('新增文档后不必重启服务。后端提供索引重建接口，调用后重新解析目录、重新向量化并覆盖索引文件，同时刷新进程内的关键词索引版本号。这一设计解决了本地存储实例驻留内存、跨进程重建不生效的问题。')

h(2, '3.4  混合检索')
p('只用向量检索时，短问句容易失败。例如“阿莫西林能吃吗”与“用法用量”段落的相似度只有 0.48，低于阈值，系统会误判为未收录。原因是问句本身信息量少，语义向量更接近“提问”而不是“剂量说明”。')
p('因此在向量之外增加一路关键词召回。BM25 对中文按字二元切分，英文与数字按整词切分，刻意不使用单字：单字（如“能”“天”“的”）几乎每个片段都有，会把无关段落全部拉回来。')
p('两路结果用加权分数融合，公式为：综合得分等于向量相似度加上 0.15 乘以归一化后的关键词得分。这里没有采用倒数排名融合（RRF）。原因是语料只有百余片段，两路召回的列表高度重合，RRF 会把排名差异抹平，实测中出现过向量分最高的“限盐”段落被挤到第三位的情况。')
p('关键词前 3 名允许绕过向量阈值，用于抢救“只靠精确词命中”的短问句；但绕过附加了 0.48 的向量下限，避免库外问题被关键词兜底误召回，细节见 5.4。')

h(2, '3.5  查询归一与多轮改写')
p('用户常说的是口语，语料写的是术语。系统内置一张对照表，把“牙疼”换成“牙痛”、“发烧”换成“发热”、“拉肚子”换成“腹泻”、“副作用”换成“不良反应”等，替换只作用于检索文本，不改变用户原问题和给模型的提示。加入这一层之后，“牙疼怎么办”从零召回变为命中布洛芬的镇痛适应症。')
p('多轮对话采用查询改写：把最近三轮对话和当前问题交给模型，改写成一句可独立检索的问句。提示词强制要求“必须输出疑问句、不得下结论”，并给出正反例。早期版本没有这条约束，模型会把“那孩子能吃吗”改写成“儿童可以服用阿莫西林，但需按体重确定剂量”，等于提前替系统答了题，检索必然跑偏。')

h(2, '3.6  生成与幻觉控制')
p('控制手段有四道。第一道是检索阈值，相似度不足的片段直接丢弃；第二道是提示词要求每个结论后标注引用编号；第三道是明确要求材料不足时必须回答未收录并说明缺什么；第四道是固定的免责声明，提示不能替代面诊。')
p('阈值过滤解决“材料不对”，提示词解决“材料够但模型乱说”，拒答分支解决“材料完全没有”。三者叠加后，库外问题（阑尾炎是否需要手术、天气、股票）在实测中稳定返回未收录，并附带就医建议。')

h(2, '3.7  流式输出与前端')
p('流式接口按四类事件返回：引用列表、增量文本、结束信息与错误。引用列表在生成开始前先返回，前端可以立刻显示“已找到几段资料”，把等待过程变得可解释。')
p('前端为左右双栏：左栏是会话列表与知识库统计，右栏是对话区。答案按 Markdown 渲染，正文中的方括号编号是可点击角标，点击后滚动到对应出处并高亮。出处卡片显示标题、章节、发布年份与相关度，靠关键词兜底命中的片段单独标注。会话只存在内存中，刷新即清空。')

h(1, '4  实验与结果')

h(2, '4.1  检索阈值')
p('阈值决定“什么算相关”。在最早的 12 片段示例语料上比较过 0.55、0.60、0.65 三档：0.60 分离最干净，但样本太少容易过拟合；0.65 会切掉正常问题。语料扩充到 137 片段后重新复核，结果见表 4，库外问题的最高分与库内问题的最低分之间有明显空隙，0.55 落在空隙内，因此保持不变。')
table('表 4  阈值复核结果',
      ['问题', '类型', '最高（或最低）向量分', '0.55 阈值下的结果'],
      [['哮喘病人能运动吗', '库内，第一名最低', '0.632', '命中 4 段'],
       ['他汀什么时候吃', '库内，短问句', '0.661', '命中 3 段'],
       ['骨折后多久能好', '库外，最高分', '0.525', '拒答'],
       ['阑尾炎需要手术吗', '库外', '0.403', '拒答'],
       ['今天天气怎么样', '库外', '0.449', '拒答']],
      [5.0, 4.2, 4.4, 3.6], ['l', 'c', 'c', 'c'])

h(2, '4.2  混合检索的前后对比')
p('表 5 是同一批问题在改进前后的结果。改进包含三件事：加入关键词召回、入库时拼接标题与章节、融合方式改为加权分。三项合并后，原先答“未收录”的问题能够命中，排序错误的段落回到第一位。')
table('表 5  混合检索改进前后',
      ['问题', '改进前', '改进后'],
      [['阿莫西林能吃吗', '0 段，回答未收录', '命中“用法用量”，得分 0.652'],
       ['阿莫西林有哪些不良反应', '“常见不良反应”0.630', '“常见不良反应”0.784，排第一'],
       ['高血压每天吃多少盐', '“限盐”0.773，排第三', '“限盐”0.773，排第一'],
       ['牙疼怎么办', '0 段', '命中布洛芬镇痛适应症'],
       ['阑尾炎需要手术吗', '误召回 1 段', '0 段，正确拒答']],
      [5.4, 5.4, 6.4], ['l', 'l', 'l'])

h(2, '4.3  生成模型对比')
p('在同一问题、同一检索结果下比较三个模型。9B 小模型虽然免费且最快，但只输出 65 个 token，一段话讲完，没有结构；GLM-5.3-Flash 结构好但耗时接近 5 秒；DeepSeek-V4.1-Flash 的速度与输出长度更均衡，最终采用。')
table('表 6  生成模型对比（同一问题，输入约 555 token）',
      ['模型', '延迟', '输出 token', '其中思考 token', '效果'],
      [['GLM-4-9B', '1.40 s', '65', '0', '一段话，无结构'],
       ['GLM-5.3-Flash', '4.68 s', '288', '91', '分点清晰，偏冗长'],
       ['DeepSeek-V4.1-Flash', '2.81 s', '214', '37', '结论加分类加警示']],
      [5.0, 2.4, 3.0, 3.4, 4.6], ['l', 'c', 'c', 'c', 'l'])

h(2, '4.4  端到端效果')
p('问题“孩子发烧 39 度 2，能吃布洛芬吗，一次吃多少”，系统同时命中儿童发热处理与布洛芬说明书两篇，答案给出适用条件（腋温 38.5 度以上）、儿童剂量（每次每公斤 5 至 10 毫克，间隔不少于 6 小时）、年龄限制（6 个月以下不推荐）、以及不推荐与对乙酰氨基酚交替使用，并说明缺少年龄和体重无法给出具体毫克数。这类“承认信息不足”的回答，比直接给一个剂量更符合医学问答的要求。')
p('问题“高血压每天吃多少盐”，回答先给结论 5 克，再列隐形盐来源与限盐勺做法，并区分一般人群与肾功能不全者的差异。库外问题“阑尾炎需要手术吗”，系统返回未收录，指出参考文献与问题无关，建议到外科面诊。')
p('延迟方面，正常网络条件下一次完整问答耗时 5.1 至 6.5 秒，其中检索约 0.4 秒，其余为模型生成；流式输出使首字在 2 至 3 秒出现。')

h(2, '4.5  成本核算')
p('成本集中在生成环节。按平台现价，输入每百万 token 1 元、输出每百万 token 4 元（空闲时段），单次问答输入约 560 token、输出约 210 token，折合 0.0014 元；高峰时段价格翻倍，约 0.0028 元。向量化模型免费，建库成本为零。')
table('表 7  单次问答成本',
      ['项目', '用量', '单价', '折合'],
      [['向量化', '建库 137 片段', '免费', '0 元'],
       ['生成输入', '约 560 token', '1 元每百万 token（空闲）', '0.00056 元'],
       ['生成输出', '约 210 token', '4 元每百万 token（空闲）', '0.00084 元'],
       ['合计', '一次问答', '—', '约 0.0014 元']],
      [3.0, 4.6, 6.0, 3.6], ['c', 'l', 'l', 'r'])

h(1, '5  工程问题与解决')
p('实现过程中遇到六类问题，其中前四个是本项目特有的，后两个与前端框架的响应式机制有关。表 8 汇总现象、原因与处理，下面挑三个讲透。')
table('表 8  已解决的问题',
      ['问题', '现象', '原因', '处理'],
      [['流式中文乱码', '接口返回的中文全部变成乱码', '响应头未声明字符集，客户端按 latin-1 解码',
        '关闭自动解码，按 UTF-8 手动解码'],
       ['流事件二次编码', '个别环境下事件内容损坏', '框架对字符串编码行为随版本变化',
        '序列化时转义非 ASCII，流内只保留 ASCII'],
       ['改写改变问句性质', '多轮追问检索跑偏', '小模型把疑问句改写成陈述句，等于替系统答题',
        '提示词限定必须输出疑问句并给正反例'],
       ['关键词兜底噪声', '库外问题也返回若干条零分片段', '关键词前 3 名无条件绕过阈值',
        '增加 0.48 的向量下限'],
       ['界面不更新', '流式生成时页面一直停在等待状态', '回调里修改的是原始对象，未经过响应式代理',
        '从数组中取回代理对象后再赋值'],
       ['消息不可见', '刷新后消息区空白', '入场动画在后台标签页被节流，停在透明度为零的首帧',
        '动画只改变位移，不改变透明度']],
      [3.0, 4.4, 5.4, 4.4], ['l', 'l', 'l', 'l'])

h(2, '5.1  流式中文乱码')
p('现象是浏览器里收到的中文全部损坏，而同样的内容用非流式接口请求是正常的。排查时先在服务端打印原始字节，发现进入业务代码前就已经是乱码，问题不在前端。根因是模型服务返回的事件流响应头没有声明字符集，客户端按默认的 latin-1 解码，中文在解码阶段即被破坏。处理办法是关闭自动解码，拿到原始字节后显式按 UTF-8 解码。')

h(2, '5.2  关键词兜底带来的噪声')
p('引入关键词召回后，库外问题也会返回三条得分为零的片段。原因是关键词前 3 名被允许无条件绕过阈值，而字二元切分在库外问题上同样能匹配到若干片段。表现为回答虽然正确拒答，引用区却挂着三条无关材料，观感很差。')
p('解决不是简单取消绕过，而是给绕过加一个更宽松的向量下限。先统计两条边界：库内问题中被绕过的片段向量分最低 0.504，库外问题中被误召回的片段最高 0.452。取 0.48 作为下限后，库内召回不受影响，库外问题的引用数量归零。')

h(2, '5.3  前端流式不更新')
p('后端日志显示请求正常返回，前端却一直停在“正在生成”。检查页面节点发现消息节点存在但内容为空。根因是回调里持有的是压入数组前的原始对象，直接改它不会触发响应式更新。改为从数组中取回代理对象再赋值后恢复正常。这个问题说明流式场景下必须确认状态修改发生在响应式对象上。')

h(1, '6  局限与后续工作')
p('语料性质是最主要的局限。当前 18 篇文档是按权威指南与说明书整理的要点，不是原文，适合演示流程，不能用于临床。正式使用需替换为国家药品监督管理局批准的说明书与现行诊疗指南原文，并重新标定阈值。')
p('检索侧还可以加一层重排。现在只有召回没有精排，Top1 准确率依赖融合分数；接入 bge-reranker 对前 8 条做交叉编码重排，通常能把最相关片段稳定提到第一。')
p('评测尚未量化。目前只有阈值扫描与前后对比，缺少标准评测集。下一步人工标注 100 道题（含 30 道库外题），统计 Recall@4 与答案正确率，作为调参依据。')
p('工程化程度有限。后端为单进程同步实现，没有并发控制、缓存与限流；上线需要加请求队列、结果缓存与备用模型。第三方接口的波动是现实风险：实测正常首字 2.3 秒，拥堵时 61 秒，极端情况 120 秒超时，可通过超时重试与备用模型缓解。')

h(1, '7  答辩 PPT 规划')

h(2, '7.1  整体节奏')
p('建议 13 页，按 12 至 14 分钟设计；若限 10 分钟，把第 8 页（多轮与口语归一）与第 9 页（模型选择）合并为一页。时间分配是：问题与目标 1 分钟，方案选型 1.5 分钟，架构与实现 3.5 分钟，数据与效果 3 分钟，工程问题 1.5 分钟，局限与总结 1.5 分钟。')
p('讲述顺序遵循“为什么做、怎么想、怎么做、做得怎样、哪里不够”的链条。评委最关心的是技术选择有没有依据，因此第 3 页的路线对比与第 6 页的混合检索数据应当讲得最实。')

h(2, '7.2  逐页内容')
table('表 9  答辩 PPT 逐页规划',
      ['页码', '标题', '必须说清的内容', '素材', '时长'],
      [['1', '封面', '题目、姓名、专业、指导教师', '无', '0.5 分'],
       ['2', '问题与目标', '三类真实问题；三条硬约束：零成本、无数据库、不留历史', '约束条目', '1 分'],
       ['3', '三条技术路线', '全托管、微调、RAG 的对比，说明为何选 RAG', '表 2 精简版', '1.5 分'],
       ['4', '系统架构', '三层结构与六步请求链路', '架构图', '1.5 分'],
       ['5', '知识库构建', '18 篇、137 块；切块参数；标题拼接的作用', '流程图与数字', '1 分'],
       ['6', '为什么需要混合检索', '短问句失败案例；加权融合而非 RRF 的原因', '表 5', '1.5 分'],
       ['7', '幻觉控制', '四道约束；库外问题稳定拒答的实测', '拒答截图', '1 分'],
       ['8', '多轮与口语归一', '改写约束；牙疼到牙痛的召回变化', '对话截图', '1 分'],
       ['9', '生成模型选择', '三个模型的延迟与 token 对比', '表 6', '1 分'],
       ['10', '工程问题', '挑两个讲透：流式乱码、兜底噪声', '报错与前后对比', '1.5 分'],
       ['11', '成本与性能', '单次低于 0.003 元；正常 5 秒级；拥堵时的最坏情况', '表 7', '0.5 分'],
       ['12', '局限与改进', '语料非原文、无重排、无评测集、依赖第三方接口', '四条', '1 分'],
       ['13', '总结与演示', '三句结论；现场演示三步', '无', '1 分']],
      [1.3, 3.6, 7.2, 3.0, 1.9], ['c', 'l', 'l', 'l', 'c'])

h(2, '7.3  演示设计')
p('现场演示控制在两分钟内，按三步走：第一步问“孩子发烧 39 度能吃布洛芬吗”，展示引用卡片与角标跳转；第二步追问“那大人呢”，展示多轮改写生效；第三步问“阑尾炎需要手术吗”，展示拒答。三步分别对应“能答、会接、不乱答”三个能力。')
p('演示前须准备两套兜底材料：一是提前录好的操作视频或截图，二是答案文本。第三方接口在答辩现场拥堵的概率不低，实测有 61 秒首字的记录，纯依赖实时演示存在风险。')

h(2, '7.4  预设提问')
p('以下十个问题覆盖了评委最可能追问的方向，建议逐条准备一句话回答。')
p('问一：为什么不用 LangChain 或 Dify。答：课设规模下自实现检索链路更可控，每个参数都能说清依据；框架的抽象层会把关键环节藏起来，答辩时反而说不清。')
p('问二：为什么不装向量数据库。答：137 个片段的矩阵点积是毫秒级，没必要引入依赖；代码保留了 Chroma 适配层，语料上千片段可直接切换。')
p('问三：阈值 0.55 怎么定的。答：扫描 137 个片段得到空隙，库外最高 0.525，库内最低 0.632，0.55 落在中间；换语料必须重新标定。')
p('问四：怎么防止模型编造。答：阈值过滤、引用编号、材料不足即拒答、免责声明四道约束，库外问题实测稳定拒答。')
p('问五：和直接问通用大模型有什么区别。答：答案绑定本地资料且可溯源；资料不足会明确说未收录，而不是凭记忆编一个看似合理的答案。')
p('问六：知识库怎么更新。答：把文件放进资料目录，调用索引重建接口即可，不需要重启服务。')
p('问七：为什么不做微调。答：需要标注数据与算力，知识更新要重训，且无法给出来源，与本项目“答案必须可溯源”的目标冲突。')
p('问八：数据合规怎么处理。答：只用公开指南与说明书要点，不接入病历与患者信息，文档与索引都留在本机。')
p('问九：怎么评估效果。答：已完成阈值扫描与前后对比；下一步标注 100 道题，统计 Recall@4 与答案正确率。')
p('问十：并发与性能如何。答：当前单进程同步，课设够用；上线需要加缓存、队列与备用模型。')

h(1, '8  结论')
p('本项目把一个可运行的医学问答系统拆成了可解释的四步：文档进库、混合召回、阈值过滤、带引用生成。三步改进有数据支撑：混合检索把“阿莫西林能吃吗”从零召回到命中用法用量，并把排序错误的“限盐”恢复到第一；阈值复核确认 0.55 在新语料上仍然有效；模型对比把单次延迟从 4.7 秒压到 2.8 秒。')
p('系统仍有明显边界：语料是要点整理而非原文，检索没有重排，评测尚未量化，性能依赖第三方接口。这些边界已经在文档中如实记录，也正是后续工作的起点。')

h(1, '附录 A  知识库文档清单')
table('表 A.1  当前收录的 18 篇文档',
      ['类别', '文档'],
      [['药品（6 篇）', '阿莫西林胶囊、布洛芬缓释胶囊、对乙酰氨基酚片、二甲双胍片、奥美拉唑肠溶胶囊、氯雷他定片'],
       ['疾病（9 篇）', '高血压、2 型糖尿病、血脂异常、高尿酸血症与痛风、幽门螺杆菌感染、流行性感冒、缺铁性贫血、儿童发热、过敏性鼻炎'],
       ['生活方式（3 篇）', '中国居民膳食指南核心推荐、科学运动处方、抗菌药物合理使用']],
      [3.4, 12.4], ['c', 'l'])

h(1, '附录 B  关键参数')
table('表 B.1  主要配置项',
      ['参数', '取值', '说明'],
      [['切块长度 / 重叠', '500 / 100 字', '按标题与段落切分'],
       ['召回条数', '8 条（向量池放大 3 倍）', '放大池用于给关键词命中片段取真实向量分'],
       ['送入生成条数', '4 条', '控制提示词长度与成本'],
       ['相似度阈值', '0.55', '见 4.1 复核'],
       ['关键词加成权重', '0.15', '相对向量分的归一化加成'],
       ['关键词绕过条数 / 下限', '3 条 / 0.48', '防库外误召回'],
       ['多轮历史轮数', '3 轮', '由前端随请求携带'],
       ['生成模型', 'DeepSeek-V4.1-Flash', '输入 1 元、输出 4 元每百万 token'],
       ['向量模型', 'bge-m3（1024 维）', '免费']],
      [4.6, 5.2, 6.0], ['l', 'l', 'l'])

# ---------- 页脚与页码 ----------
for section in doc.sections:
    section.footer.is_linked_to_previous = False

body_sec = doc.sections[-1]
sectPr = body_sec._sectPr
pg = OxmlElement('w:pgNumType')
pg.set(qn('w:start'), '1')
try:
    sectPr.insert_element_before(pg, 'w:cols', 'w:formProt', 'w:vAlign', 'w:noEndnote',
                                 'w:titlePg', 'w:textDirection', 'w:bidi', 'w:rtlGutter',
                                 'w:docGrid', 'w:printerSettings', 'w:sectPrChange')
except Exception:
    sectPr.append(pg)

footer_p = body_sec.footer.paragraphs[0]
footer_p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
footer_p.paragraph_format.first_line_indent = Pt(0)
frun = footer_p.add_run()
fld1 = OxmlElement('w:fldChar')
fld1.set(qn('w:fldCharType'), 'begin')
finstr = OxmlElement('w:instrText')
finstr.set(qn('xml:space'), 'preserve')
finstr.text = ' PAGE '
fld2 = OxmlElement('w:fldChar')
fld2.set(qn('w:fldCharType'), 'end')
for el in (fld1, finstr, fld2):
    frun._r.append(el)
style_run(frun, '宋体', 'Times New Roman', 9)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print('saved:', OUT)
print('paragraphs:', len(doc.paragraphs), 'tables:', len(doc.tables))