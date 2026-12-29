"""Reviewed demonstration data. Scope and interpretation are fixed for these fixtures only.
The real Skill consumes ordinary JSON deltas, not this teaching shorthand.
"""

SCENARIOS = {
    "cards": ("课间十分钟", "从一份备课纪要做离线自测卡", "备课纪要"),
    "library": ("借阅台账", "接手旧台账，送修的书不再可借", "流通组交接本"),
}

# id -> (source line, proposed value). None means use the entire source line.
PREFILL = {
    "cards": {"goal": (5, None), "format": (6, None), "offline": (7, "是"),
              "retain": (8, "否"), "success": (11, None)},
    "library": {"goal": (5, None), "format": (6, None), "old": (7, "是"),
                "retain": (8, "是"), "success": (12, None)},
}


def fact(note, source, state="已核实"):
    return dict(state=state, note=note, sources=source.split())


def stage(number, sources, notes, conditions, *, approved=False):
    """Four core items, then three individually justified conditional items."""
    assert len(notes) == 4 and len(conditions) == 3
    status = "已批准" if approved else "已核实"
    checks = {f"{number}.{i}": fact(note, sources, status) for i,note in enumerate(notes, 1)}
    for i, item in enumerate(conditions, 1):
        checks[f"{number}.C{i}"] = item if isinstance(item, dict) else fact(item, sources, "不适用")
    return checks


def moment(phase, title, prompt, learned, actions, *, add="", checks=None, results=None,
           risks=None, change=None):
    delta = {"actions": [dict(do=do, why=why) for do, why in actions]}
    for key, val in (("checks", checks), ("results", results), ("risks", risks)):
        if val:
            delta[key] = val
    delta["change"] = change
    return dict(phase=phase, title=title, prompt=prompt, learned=learned,
                add=add.split(), delta=delta)


def study(which):
    if which == "cards":
        notes = ["按热度检索三类入口，注明取样范围。","三款学习工具对照首次断网要求。",
                 "核对日期、Stars、Forks、维护和问题记录。","选单页候选做离线实测，暂不采用源码。"]
    else:
        notes = ["按工具及 SQLite 迁移关键词寻找候选。","对照 Alembic、sqlite-utils 和已归档工具。",
                 "已有热度、发行与退役依据。","同一输入对比两个工具版本，控制其他变量。"]
    evidence = "research.md"
    conditions = ["只做行为对照，不分发或复用候选。", "候选未用作交付依赖，试跑风险在调研中另查。",
                  "没有引用研究基线。"]
    if which == "library":
        conditions[1] = fact("核对约束丢失的原始报告及修复说明。", evidence)
    else:
        conditions[1] = fact("核对外部脚本依赖及公开问题记录，不从空列表推断无故障。", evidence)
    return stage("02", evidence, notes, conditions)


def cards():
    profile = "notes.md"
    needs = stage("01",profile,
        ["学生在无网络的教室课前复习。","交付独立文件，不保存练习记录。",
         "输入两列、揭示答案、自评并重练。","三题分流、错行修正、主标题与真实试用。"],
        ["首版没有研究结论。","没有待迁移的旧题库。",fact("断网首开仍须可用。",profile,"已批准")],
        approved=True)
    trial = stage("03","trial.md",
        ["锁定 FlashLearn 的提交。","隔离上下文测试文件入口。","有标题，未挂载任何操作界面。",
         "首次断网启动失败，做题和重练未验证。"],
        [fact("外部脚本在该环境不可取得，未拆分单独影响。","trial.md"),
         "未修改原版或替换外部服务。","不涉及论文复现。"])
    design = stage("04","design.md",
        ["浏览器原生单页，没有远程运行依赖。","逐行解析与本轮待练列表分开处理。",
         "独立实现课堂的最短操作流程。","断网、错行、键盘及状态恢复分别验收。"],
        ["首期不持久化。","无远端服务或共享状态。",fact("验证离线首开并保留旧文件。","design.md","已批准")],
        approved=True)
    code_refs = "cards.html:88-154 design.md"
    build = stage("05",code_refs,
        ["浏览器直接打开 cards.html。","输入、回想、自评和重练均接到页面。",
         "从三道样题或两列文本开始。","先检查离线与每个视图的标题，体验待核。"],
        ["自写，无第三方运行依赖。","不承接旧数据。","单一 HTML 文件。"])
    first = stage("06","first.md notes.md",
        ["核对首题答案隐藏和页面主标题。","浏览器进入第一题后运行 axe。",
         "答题视图没有可见一级标题。","其余流程中止，记录失败位置。"],
        [fact("主标题需修正并回归。","first.md","部分"),
         fact("尚未请学生体验。","notes.md","缺证"),
         "单一交付物，无研究结论。"])
    first["06.1"] = fact("首轮仅覆盖部分标准。","first.md","部分")
    final = stage("06","acceptance.md notes.md",
        ["技术测试已覆盖主要路径，待补学生反馈。","七组浏览器视口实际完成。",
         "三题只重练第一题，错误可修正。","技术缺陷已回归，用户体验仍未知。"],
        [fact("主标题修正后，七组均已复测。","first.md acceptance.md"),
         fact("没有学生独立操作记录。","acceptance.md","缺证"),
         "仅一份文件，视口作为同一产物的回归条件。"])
    risk = dict(test="在断网的新上下文中打开文件，确认能完整做题。")
    return [
        moment("00","核对项目画像","手头只有一页备课纪要，能先帮我看看吗？",
            "原文支持五项预填。提交前不采用表单回答，其他材料仍可独立检查。",
            [("核对上半区来源","确认断网是首次打开就要满足的条件。"),
             ("先读备课纪要","即使暂不交卷，也可以先检查范围。")],add="notes.md"),
        moment("01","从纪要提取需求","机房没网。只要能在课前重练做错的题。",
            "测试角色确认来源并补充使用环境。将原始纪要作为批准依据，保留“不保存”的首版限定。",
            [("找能双击打开的候选","课堂不方便为每台机器安装软件。"),
             ("先写三题样例","确定什么才算只重练错题。")],checks=needs),
        moment("02","按交付条件筛选","星数最多的学习工具一定最合适吗？",
            "Anki 有 33,794 星，但安装条件不同。21 星的 FlashLearn 更接近单文件，先检验首次断网。",
            [("跑无缓存断网试验","直接打开文件不保证脚本都在本机。"),
             ("比较自行实现成本","只要三步交互，完整学习系统的维护可能过重。")],
            add="research.md",checks=study("cards")),
        moment("03","有标题，没法答题","我能打开网页，算复现成功了吗？",
            "三种浏览器都只有标题。五项必要材料已齐，实际结果仍是启动失败。没有据此评价在线版。",
            [("独立实现本地单页","课堂要求首次断网可用。"),
             ("评估打包依赖","如果确实需要候选的其他功能，可以先查许可和维护成本。")],
            add="trial.md",checks=trial,
            results={"03":fact("首开未出现操作界面。","trial.md","启动失败")},
            risks={"首次断网":dict(**fact("候选依赖外部脚本。","trial.md","本地已复现"),**risk)}),
        moment("04","确定交付边界","每台机器只收一份 HTML，关掉就清空。",
            "采用浏览器原生控件，题目只保留在当前页。确认错误恢复、重练和刷新边界。",
            [("做最小练习流程","验证题目如何进入和离开待练列表。"),
             ("先备错误输入","看漏写答案时会不会丢掉整段原文。")],
            add="design.md",checks=design),
        moment("05","从样题到重练","已经能做三道题，能交付了吗？",
            "已经找到真实调用和交付入口。尚无验收记录，不把打开页面当作验收。",
            [("跑键盘全程","检查每次换题后焦点在哪里。"),
             ("试缺列和空行","检验错误行能否定位并恢复。")],
            add="cards.html",checks=build,
            results={"05":fact("交互已接入，逐视图验收待做。",code_refs,"部分实现")}),
        moment("06","第一次验收失败","打开第一题后，还能识别当前主标题吗？",
            "axe 在答题视图报告缺少一级标题。输入区的标题随视图隐藏，首轮在这里中止。",
            [("补当前视图的标题","让答题、总结各自提供可识别的主标题。"),
             ("检查其他切换状态","同样的问题可能出现在总结视图。")],
            add="first.md",checks=first,results={"06":fact("首题主标题缺失。","first.md","失败")}),
        moment("05","已修正，尚待复测","改完标题，先不要替我宣布通过。",
            "重新检查两个视图的标题和输入标题。受影响的执行结论已撤回，候选的失败证据仍在。",
            [("复测原触发路径","确认进入第一题时能识别主标题。"),
             ("扩大到窄屏和触控","检查布局、输入修正及重练。")],
            checks={"05.4":fact("已修正主标题，尚待复测。","cards.html:53-80")},
            results={"05":fact("已完成标题修正。","cards.html:53-80","已实现")},
            change=dict(title="修正答题和总结视图的标题",why="原结果只适用于修正前页面。",
                        affected=["05.4","06.2","06.3","06.4","06.C1"])),
        moment("06","技术通过，待体验","技术测试过了，还缺哪一件事？",
            "7 组浏览器操作都通过，35 次错误输入均能恢复。尚无学生独立试用反馈，所以保留待体验。",
            [("请学生独立完成一轮","观察是否理解“只练错题”，避免用自动化替代体验。"),
             ("检查真实机房设备","真实键盘和浏览器策略可能与模拟环境不同。")],
            add="acceptance.md",checks={**final, "05.4":fact("标题问题已复测，学生反馈待补。","cards.html:53-80 acceptance.md")},
            results={"06":fact("技术复测已通过，缺真实体验。","acceptance.md","待体验")},
            risks={"首次断网":dict(**fact("独立单页已通过，候选未修复。","acceptance.md","范围内通过"),**risk)})
    ]

def library():
    needs = stage("01","notes.md",
        ["送修后不能继续出现在可借名单。","既有台账只在副本上演练。",
         "复制、转换、核对、回滚和重试。","编号不变，空值待核对，只有在架可借。"],
        ["没有研究基线。",fact("保留三条记录与原库。","notes.md","已批准"),
         "无需特定设备、敏感数据、离线安装或角色权限。"],approved=True)
    trial = stage("03","trial.md",
        ["sqlite-utils 3.38 和 4.4 的字段改名。","同一输入，两个独立 Python 环境。",
         "命令都成功，写错值的结果不同。","保留旧约束也不会自动允许维修。"],
        ["工具执行没有阻塞。","两个原版分别执行，未改源码或依赖约束。","仅做工程验证。"])
    design = stage("04","design.md",
        ["标准库能完成此次副本试验。","单一状态外键和明确的旧值映射。","事务复制，旧程序明确停止。",
         "检查非法写入、故障回滚、重复升级。"],
        [fact("保留 v1，NULL 映射到待核对。","design.md","已批准"),
         "仅隔离副本，停写后切换，无并发。","单一既有解释器环境，未承诺分发包。"],approved=True)
    src="upgrade.py legacy.py"
    build = stage("05",src,
        ["upgrade.py 为演练入口。","从 v1 复制并映射状态，送修后输出借阅资格。",
         "运行 python upgrade.py。","未处理生产库切换后的反向合并。"],
        ["只用现有标准库，未分发候选组件。",fact("备份、版本检查、失败回滚与重试。",src),
         "仅一套升级命令。"])
    def tested(v):
        files="checks.py v2.md" if v==2 else "checks.py extra_checks.py v2.md v3.md"
        return stage("06",files,
            ["覆盖旧值、异常、幂等性和新状态。","已执行八项。" if v==2 else "十项均执行，包含原八项。",
             "实测结果与本轮要求一致。","该版样本内未发现偏差。真实库未测。"],
            [fact("原误报与修正后的借阅结果分开核对。",files),
             "本案例是脚本验证，没有主观界面目标。","单一运行目标，不主张多平台结论。"])
    risk = dict(test="把 001 送修，逐项核对编号、状态、可借名单。")
    return [
        moment("05","从旧代码接入","我已经写了代码，能从这里开始吗？",
            "问卷还没提交，先查旧查询。即使 001 已经送修，旧程序仍把它列作可借。",
            [("查交接本中的旧值","空白状态不能直接算作在架。"),
             ("保留反例","升级后需要重新运行同一条查询。")],
            add="notes.md legacy.py old-run.md",
            checks={"05.1":fact("定位旧查询与样本。","legacy.py"),
                    "05.2":fact("旧应用不识别新标志。","legacy.py old-run.md","部分"),
                    "05.3":fact("python legacy.py 在内存中复现。","old-run.md"),
                    "05.4":fact("送修后仍列作可借。","old-run.md")},
            results={"05":fact("原程序可运行，送修需求未实现。","old-run.md","部分实现")},
            risks={"错误放行":dict(**fact("旧查询完全忽略新布尔列。","old-run.md","本地已复现"),**risk)}),
        moment("01","补齐旧数据语义","旧记录能留下来吗？没填状态的书怎么办？",
            "角色确认旧库和持久化要求。问卷触发数据演进、兼容实现、回归检查。空值进入待核对。",
            [("核对旧表约束","确定哪些新值实际能写入。"),
             ("列出切换前的回退点","避免在唯一副本上试验。")],checks=needs),
        moment("02","查版本与修复","成熟迁移工具能直接解决问题吗？",
            "检查热度、归档和修复。上游 #762 记录 CHECK 约束丢失，不能直接推定本地也有问题。",
            [("对照两个发行版","直接比较改名前后的约束。"),
             ("先划业务边界","库工具不能替馆员决定何时允许借出。")],
            add="research.md",checks=study("library")),
        moment("03","两个成功退出码","两次都显示成功，怎么知道哪一次可信？",
            "3.38 和 4.4 都保留三条记录。前者接受拼错的值，后者仍拒绝新值。已复现改名行为，尚未完成业务升级。",
            [("把新旧值做成对照","确保未知、维修和在架具有不同含义。"),
             ("验证旧查询","升级后旧客户端不能悄悄误报。")],
            add="trial.md",checks=trial,
            results={"03":fact("两版改名与写入结果均已观察。","trial.md","已复现")}),
        moment("04","决定怎样升级","不要每来一个新状态就加一个布尔列。",
            "使用受外键约束的单一状态，旧库保持不动。以复制后的中断、重复执行和错值作为回归样本。",
            [("在临时副本实现升级","保持原件，便于比对。"),
             ("先验证中断场景","确认复制失败时仍能使用旧库。")],
            add="design.md",checks=design),
        moment("05","先改内存副本","要看得出哪些书能借，旧程序也得有明确反馈。",
            "新表使用独立名称，旧查询在副本上明确停止。已定位实现，仍需运行验收。",
            [("跑旧查询回归","确认旧读法不能静默通过。"),
             ("测试外键开关","防止新连接未启用外键时写入错值。")],
            add="upgrade.py",checks=build,results={"05":fact("副本升级逻辑已接入。",src,"已实现")},
            risks={"错误放行":dict(**fact("状态改为外键，待复测。","upgrade.py","已处理待复测"),**risk)}),
        moment("06","第二版八项通过","送修的书还会被列为可借吗？",
            "001 维修中、002 借出、003 待核对，均不可借。复制后中断可回滚，重跑保留状态。只在样本内成立。",
            [("查看原程序误报","对照改动解决了什么。"),
             ("规划真实切换演练","当前结果不能证明生产备份可恢复。")],
            add="checks.py v2.md",checks=tested(2),results={"06":fact("第二版八项通过。","v2.md","通过")},
            risks={"错误放行":dict(**fact("送修和未知均不再可借。","v2.md","范围内通过"),**risk)}),
        moment("01","追加“遗失”","刚验收完，又有人提出遗失的书也不能借。",
            "只撤回受新要求影响的结论。旧版八项仍是历史事实，不能拿来当作遗失状态的验收。",
            [("明确遗失的合法组合","避免把遗失和维修当成两个独立开关。"),
             ("保留旧版回归","新状态不应改变已有三条记录的含义。")],
            add="change.md",change=dict(title="新增遗失",why="旧版只验证拒绝 lost，未验证它作为合法值的写入和显示。",
                affected=["01.2","01.4","04.2","04.C1","05.1","05.2","05.3","05.4","05.C2",
                          "06.1","06.2","06.3","06.C1"])),
        moment("05","扩展字典，未重测","不用再加字段，能否保持原来的借阅规则？",
            "第三版只补字典行和版本切换。实现与范围已有新依据，验收仍待执行。",
            [("核对列定义和重复执行","确保没有增加字段或重复定义。"),
             ("重跑送修样本","避免新增状态使原来的回归失效。")],
            add="extend.py",
            checks={"01.2":fact("加入遗失。","notes.md change.md","已批准"),
                "01.4":fact("新增遗失及字典幂等检查。","change.md","已批准"),
                "04.2":fact("遗失沿用单状态与不可借规则。","change.md design.md","已批准"),
                "04.C1":fact("只扩展合法值，不加列。","change.md","已批准"),
                "05.1":fact("扩展接在第二版升级之后。","extend.py upgrade.py"),
                "05.2":fact("新版本扩展字典。","extend.py upgrade.py"),
                "05.3":fact("第三版入口为 python extend.py。","extend.py"),
                "05.4":fact("本次没有生产切换。","extend.py design.md"),
                "05.C2":fact("v2 到 v3 的独立事务。","extend.py upgrade.py")},
            results={"05":fact("第三版状态扩展已接入。","extend.py","已实现")}),
        moment("06","第三版十项通过","现在给我看全表，旧功能和新需求都要看。",
            "十项包含旧的八项和两项新检查。重复扩展没有多加列或状态。实测范围是三条合成馆藏的内存副本。",
            [("回看新增需求时的表","区分哪些检查沿用，哪些需要重做。"),
             ("评估真实数据备份","生产演练前仍需确认停写窗口和恢复方案。")],
            add="extra_checks.py v3.md",checks=tested(3),results={"06":fact("样本内十项通过。","v3.md","通过")})
    ]
