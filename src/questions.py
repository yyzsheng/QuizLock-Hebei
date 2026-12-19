"""QuizLock 内置题库；默认使用河北初一通用课标版。

题目没有照抄教材，便于后续按照实际教材目录替换或扩充。
每题字段：question、choices、answer、subject、difficulty、explanation。
"""
from __future__ import annotations

from classics_extra import EXTRA_CLASSICS_QUESTIONS
from english_grade7 import ENGLISH_GRADE7_QUESTIONS
from placement_grade7 import PLACEMENT_GRADE7_QUESTIONS
from question_bank import load_question_banks, normalise_question


def _q(
    question: str,
    choices: tuple[str, str, str, str],
    answer: str,
    subject: str,
    difficulty: str,
    explanation: str | None = None,
) -> dict:
    # 题库录入时省略难度的题目按“提高题”处理，便于家长继续追加题目。
    if explanation is None:
        explanation = difficulty
        difficulty = "moderate"
    letters = ("A", "B", "C", "D")
    return {
        "question": question,
        "choices": [f"{letter}. {choice}" for letter, choice in zip(letters, choices)],
        "answer": answer,
        "subject": subject,
        "difficulty": difficulty,
        "explanation": explanation,
    }


MATH_QUESTIONS = [
    _q("解方程：2x＋5＝17，x等于多少？", ("5", "6", "7", "8"), "B", "数学", "easy", "两边先减5，得2x＝12，再除以2，所以x＝6。"),
    _q("下列哪一个是 x²－9 的正确因式分解？", ("(x－9)(x＋1)", "(x－3)²", "(x＋3)(x－3)", "(x＋9)(x－1)"), "C", "数学", "easy", "平方差公式：a²－b²＝(a＋b)(a－b)。"),
    _q("化简 √50 的结果是？", ("5√2", "10√5", "25√2", "2√5"), "A", "数学", "moderate", "50＝25×2，所以√50＝√25×√2＝5√2。"),
    _q("点P(－3，2)关于y轴对称的点是？", ("(－3，－2)", "(3，2)", "(3，－2)", "(2，－3)"), "B", "数学", "easy", "关于y轴对称时横坐标变号，纵坐标不变。"),
    _q("一个三角形的两个内角为50°和60°，第三个内角是？", ("60°", "65°", "70°", "80°"), "C", "数学", "easy", "三角形内角和为180°，第三角＝180°－50°－60°＝70°。"),
    _q("已知两边及其夹角分别相等，判定两个三角形全等使用？", ("SSS", "SAS", "ASA", "AAS"), "B", "数学", "easy", "两边及其夹角对应相等是边角边（SAS）。"),
    _q("0.00056用科学记数法表示为？", ("5.6×10⁻⁴", "5.6×10⁻³", "56×10⁻⁵", "0.56×10⁻³"), "A", "数学", "moderate", "小数点向右移动4位得到5.6，因此指数是－4。"),
    _q("2⁻³的值是？", ("－8", "－1/8", "1/6", "1/8"), "D", "数学", "easy", "负整数指数：a⁻ⁿ＝1/aⁿ，所以2⁻³＝1/8。"),
    _q("解分式方程：2/x＝1/3（x≠0），x等于？", ("3", "5", "6", "8"), "C", "数学", "moderate", "交叉相乘得x＝2×3＝6，且6不使分母为0。"),
    _q("一次函数 y＝－2x＋3，当x＝2时，y等于？", ("－1", "1", "5", "7"), "A", "数学", "easy", "代入x＝2：y＝－2×2＋3＝－1。"),
    _q("一次函数 y＝3x－1 的图像从左向右怎样变化？", ("下降", "上升", "保持不变", "无法判断"), "B", "数学", "easy", "一次项系数3＞0，所以y随x增大而增大。"),
    _q("平行四边形一定具有的性质是？", ("四个角都是直角", "四条边都相等", "对角线互相垂直", "两组对边分别相等"), "D", "数学", "easy", "平行四边形的两组对边分别平行且相等。"),
    _q("矩形的两条对角线具有怎样的关系？", ("相等且互相平分", "垂直但不相等", "只相等不平分", "互相垂直平分"), "A", "数学", "moderate", "矩形是特殊平行四边形，对角线相等且互相平分。"),
    _q("菱形的对角线一定？", ("相等", "互相垂直", "都等于边长", "不相交"), "B", "数学", "moderate", "菱形的对角线互相垂直平分，但不一定相等。"),
    _q("16的算术平方根是？", ("－4", "±4", "4", "8"), "C", "数学", "easy", "算术平方根规定为非负数，所以√16＝4。"),
    _q("x²＋6x＋9可以写成？", ("(x＋3)²", "(x－3)²", "(x＋9)(x＋1)", "x(x＋6)＋9x"), "A", "数学", "easy", "完全平方公式：x²＋2×3×x＋3²＝(x＋3)²。"),
    _q("(a＋b)²等于？", ("a²＋b²", "a²＋2ab＋b²", "a²－2ab＋b²", "2a²＋2b²"), "B", "数学", "easy", "和的完全平方公式为(a＋b)²＝a²＋2ab＋b²。"),
    _q("分式 1/(x－2) 有意义时，x应满足？", ("x＝2", "x≠2", "x＞2", "x＜2"), "B", "数学", "easy", "分式分母不能为0，因此x－2≠0，即x≠2。"),
    _q("数据2、4、4、6的平均数是？", ("3", "4", "4.5", "5"), "B", "数学", "easy", "平均数＝(2＋4＋4＋6)÷4＝4。"),
    _q("数据1、3、7、9、10的中位数是？", ("3", "6", "7", "9"), "C", "数学", "easy", "5个有序数据中位于正中间的第3个数是7。"),
    _q("掷一枚均匀六面骰子，点数大于4的概率是？", ("1/6", "1/3", "1/2", "2/3"), "B", "数学", "moderate", "大于4的是5和6，共2种；概率为2/6＝1/3。"),
    _q("直角三角形两条直角边长为3和4，斜边长为？", ("5", "6", "7", "8"), "A", "数学", "easy", "勾股定理：斜边²＝3²＋4²＝25，所以斜边为5。"),
    _q("等腰三角形顶角为40°，每个底角是？", ("40°", "60°", "70°", "80°"), "C", "数学", "moderate", "两个底角相等，各为(180°－40°)÷2＝70°。"),
    _q("三角形的一个外角等于？", ("与它相邻的内角", "两个不相邻内角的和", "三个内角的和", "任意一个内角的两倍"), "B", "数学", "easy", "三角形外角等于与它不相邻的两个内角之和。"),
    _q("解不等式：x＋2＞5，结果是？", ("x＞3", "x＜3", "x＞7", "x＜7"), "A", "数学", "easy", "不等式两边同时减2，得到x＞3。"),
    _q("解方程：3(x－2)＝2x＋4，x等于？", ("8", "9", "10", "12"), "C", "数学", "moderate", "展开得3x－6＝2x＋4，移项得x＝10。"),
    _q("把1/√2的分母有理化，结果是？", ("√2", "√2/2", "2√2", "1/2"), "B", "数学", "moderate", "分子分母同乘√2，得到√2/2。"),
    _q("－8的立方根是？", ("－4", "－2", "2", "4"), "B", "数学", "easy", "因为(－2)³＝－8，所以－8的立方根是－2。"),
    _q("√7位于哪两个相邻整数之间？", ("1和2", "2和3", "3和4", "4和5"), "B", "数学", "moderate", "2²＝4＜7＜9＝3²，所以2＜√7＜3。"),
    _q("点(0，－2)位于？", ("x轴上", "y轴上", "第一象限", "第四象限"), "B", "数学", "easy", "横坐标为0的点位于y轴上。"),
    _q("下列函数中，y是x的正比例函数的是？", ("y＝3x", "y＝3x＋1", "y＝3/x", "y＝x²"), "A", "数学", "easy", "正比例函数形式为y＝kx（k≠0）。"),
    _q("一次函数y＝kx＋b经过(1，2)和(2，5)，k等于？", ("1", "2", "3", "4"), "C", "数学", "difficult", "斜率k＝(5－2)/(2－1)＝3。"),
    _q("平行四边形一个内角为70°，与它相邻的内角为？", ("70°", "90°", "100°", "110°"), "D", "数学", "moderate", "平行四边形相邻内角互补，所以为180°－70°＝110°。"),
    _q("边长为3的正方形，对角线长为？", ("3", "3√2", "6", "9"), "B", "数学", "moderate", "由勾股定理，对角线＝√(3²＋3²)＝3√2。"),
    _q("梯形两底长分别为6和10，中位线长为？", ("4", "6", "8", "16"), "C", "数学", "moderate", "梯形中位线等于两底和的一半：(6＋10)÷2＝8。"),
    _q("分式 (x＋1)/(x²－4) 有意义时，x不能取？", ("0和1", "1和2", "－2和2", "－1和1"), "C", "数学", "difficult", "x²－4＝(x－2)(x＋2)，分母为0时x＝±2。"),
    _q("1/x＋1/y（xy≠0）的结果是？", ("2/(x＋y)", "(x＋y)/xy", "1/xy", "xy/(x＋y)"), "B", "数学", "moderate", "通分到公分母xy，分子为y＋x。"),
    _q("能判定三角形为直角三角形的一组边长是？", ("2、3、4", "3、4、5", "4、5、6", "5、6、7"), "B", "数学", "moderate", "3²＋4²＝5²，满足勾股定理的逆定理。"),
    _q("方程x²＝25的解是？", ("x＝5", "x＝－5", "x＝±5", "x＝25"), "C", "数学", "easy", "5和－5的平方都等于25，所以x＝±5。"),
    _q("若a＞b，则下列不等式一定正确的是？", ("a－3＜b－3", "2a＞2b", "－a＞－b", "a/2＜b/2"), "B", "数学", "difficult", "不等式两边同乘正数2，方向不变；同乘－1才会变号。"),
]


ENGLISH_QUESTIONS = [
    _q("Choose the correct word: He ___ basketball every Saturday.", ("play", "plays", "played", "playing"), "B", "英语", "easy", "主语He是第三人称单数，一般现在时动词用plays。"),
    _q("I have lived here ___ three years.", ("since", "for", "at", "from"), "B", "英语", "easy", "three years表示一段时间，和现在完成时搭配用for。"),
    _q("I ___ my homework when my friend called me.", ("do", "did", "was doing", "am doing"), "C", "英语", "电话打来时作业正在进行，用过去进行时was doing。"),
    _q("Tom is ___ than his brother.", ("tall", "taller", "tallest", "the taller"), "B", "英语", "句中有than，两者比较使用比较级taller。"),
    _q("This book is as ___ as that one.", ("interesting", "more interesting", "most interesting", "interest"), "A", "英语", "as...as中间使用形容词或副词原级。"),
    _q("You look tired. You ___ have a rest.", ("should", "may not", "mustn't", "can't"), "A", "英语", "should表示建议：你应该休息一下。"),
    _q("If it rains tomorrow, we ___ at home.", ("stay", "stayed", "will stay", "staying"), "C", "英语", "真实条件句遵循主将从现：if从句一般现在时，主句用will。"),
    _q("There ___ two books and a pen on the desk.", ("is", "are", "was", "be"), "B", "英语", "there be遵循就近原则，最靠近的主语two books是复数。"),
    _q("My sister enjoys ___ music after school.", ("listen", "listens", "to listen", "listening to"), "D", "英语", "enjoy doing sth.；listen后接宾语要加to。"),
    _q("Please ___ my dog while I am away.", ("look at", "look for", "look after", "look up"), "C", "英语", "look after意为“照顾”；look for是“寻找”。"),
    _q("May I ___ your dictionary?", ("borrow", "lend", "keep to", "take from"), "A", "英语", "borrow表示“借入”；lend表示“借出”。"),
    _q("There isn't ___ milk in the fridge.", ("many", "much", "a few", "several"), "B", "英语", "milk是不可数名词，否定句中用much修饰。"),
    _q("Only ___ students knew the answer, so the teacher explained it again.", ("a few", "few", "a little", "little"), "A", "英语", "only a few students 表示只有少数学生，students 是可数名词复数。"),
    _q("She ___ the movie twice.", ("sees", "saw", "has seen", "is seeing"), "C", "英语", "twice表示截至现在的经历，使用现在完成时has seen。"),
    _q("English ___ in many countries.", ("speaks", "is spoken", "spoke", "is speaking"), "B", "英语", "英语是“被说”，一般现在时被动语态为is spoken。"),
    _q("We plan ___ the science museum this weekend.", ("visit", "visiting", "to visit", "visited"), "C", "英语", "plan to do sth.表示“计划做某事”。"),
    _q("Would you mind ___ the window?", ("open", "opening", "to open", "opened"), "B", "英语", "mind doing sth.，因此用opening。"),
    _q("The girl ___ won the race is my classmate.", ("which", "who", "where", "whose"), "B", "英语", "先行词the girl指人，关系词在从句中作主语，用who。"),
    _q("___ Tom nor Jack has been to Beijing.", ("Both", "Either", "Neither", "All"), "C", "英语", "neither...nor...表示“两者都不”。"),
    _q("We stayed indoors ___ the heavy rain.", ("because", "because of", "so", "although"), "B", "英语", "heavy rain是名词短语，前面用because of；because后接句子。"),
    _q("He got up early ___ he could catch the first bus.", ("so that", "because of", "but", "unless"), "A", "英语", "so that表示目的：“为了能赶上第一班车”。"),
    _q("My father ___ walk to work, but now he drives.", ("is used to", "used to", "uses to", "was using"), "B", "英语", "used to do表示“过去常常做，现在不再做”。"),
    _q("She is used to ___ up early.", ("get", "gets", "getting", "got"), "C", "英语", "be used to doing表示“习惯做某事”，to是介词。"),
    _q("You won't pass the exam ___ you work hard.", ("if", "unless", "because", "when"), "B", "英语", "unless＝if...not，句意为“除非努力，否则不会通过”。"),
    _q("My teacher gave me some useful ___.", ("advices", "advice", "an advice", "advise"), "B", "英语", "advice是不可数名词；advise是动词。"),
    _q("Could you give me some ___ about the train times?", ("informations", "information", "an information", "inform"), "B", "英语", "information是不可数名词，没有复数形式。"),
    _q("He is one of the ___ students in our class.", ("tall", "taller", "tallest", "most tall"), "C", "英语", "one of the＋形容词最高级＋复数名词。"),
    _q("—___ do you exercise? —Three times a week.", ("How long", "How far", "How often", "How soon"), "C", "英语", "询问频率“三次一周”使用How often。"),
    _q("It ___ me half an hour to walk to school.", ("takes", "spends", "pays", "costs"), "A", "英语", "It takes sb. some time to do sth.是固定句型。"),
    _q("If you keep practicing, you will make great ___.", ("progress", "progresses", "a progress", "progressing"), "A", "英语", "make progress意为“取得进步”，progress通常不可数。"),
    _q("—Would you mind turning down the music? —___.", ("Never mind", "Of course not", "Yes, I would", "That's all right"), "B", "英语", "同意“不介意”应回答Of course not。"),
    _q("___ you please help me carry this box?", ("Must", "Could", "Shouldn't", "Need"), "B", "英语", "Could you please...? 是礼貌请求。"),
    _q("Read: Lily gets up at 6:30 and rides to school. How does Lily go to school?", ("By bus", "By bike", "On foot", "By car"), "B", "英语", "rides to school表示骑自行车上学，即by bike。"),
    _q("Read: The library closes at 5 p.m. It is 4:30 now. How much time is left?", ("15 minutes", "30 minutes", "45 minutes", "60 minutes"), "B", "英语", "从4:30到5:00还有30分钟。"),
    _q("Read: Ben likes math, but English is his favorite subject. Which subject does he like best?", ("Math", "English", "Science", "Chinese"), "B", "英语", "favorite表示“最喜欢的”，所以答案是English。"),
    _q("Read: Amy was ill yesterday, so she didn't go to school. Why was Amy absent?", ("She was busy", "She was ill", "She was late", "She travelled"), "B", "英语", "原文明确说Amy was ill yesterday。"),
    _q("You ___ feed the animals in the zoo. It is dangerous.", ("needn't", "mustn't", "could", "may"), "B", "英语", "mustn't表示“禁止、不许”；needn't表示“不必”。"),
    _q("___ my brother and I enjoy playing chess.", ("Both", "Either", "Neither", "Each"), "A", "英语", "both A and B表示“A和B两者都”。"),
    _q("You can choose ___ tea or coffee.", ("both", "neither", "either", "all"), "C", "英语", "either...or...表示“两者中任意一个”。"),
    _q("Jenny is good at ___ stories in English.", ("write", "writing", "to write", "wrote"), "B", "英语", "be good at中的at是介词，后接动名词writing。"),
    _q("I prefer reading books ___ watching short videos.", ("than", "to", "with", "for"), "B", "英语", "prefer A to B表示“比起B更喜欢A”。"),
    _q("On his way home, he stopped ___ an old friend.", ("talk", "talking", "to talk to", "talked"), "C", "英语", "stop to do表示停下原来的事去做另一件事。"),
    _q("The boy is old enough ___ himself.", ("look after", "looking after", "to look after", "looked after"), "C", "英语", "形容词＋enough＋to do，表示“足够……可以做”。"),
    _q("The box is ___ heavy for me to carry.", ("so", "enough", "too", "very"), "C", "英语", "too...to...表示“太……而不能……”。"),
]

# 英语题按初二通用难度重新分层；未列出的题目保持“提高”。
for _index, _item in enumerate(ENGLISH_QUESTIONS):
    if _index in {0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11}:
        _item["difficulty"] = "easy"
    elif _index in {14, 16, 17, 18, 20, 21, 22, 23, 26, 36, 40, 41, 42, 43}:
        _item["difficulty"] = "difficult"


CLASSICS_SOURCES = {
    "《三国演义》": "https://zh.wikisource.org/zh-hans/三国演义",
    "《水浒传》": "https://zh.wikisource.org/zh-hans/水浒传",
    "《西游记》": "https://zh.wikisource.org/zh-hans/西游记",
    "《红楼梦》": "https://zh.wikisource.org/zh-hans/紅樓夢",
}


def _classic(
    work: str,
    question: str,
    choices: tuple[str, str, str, str],
    answer: str,
    difficulty: str,
    explanation: str,
) -> dict:
    item = _q(
        f"{work}：{question}",
        choices,
        answer,
        "四大名著",
        difficulty,
        explanation,
    )
    item["work"] = work
    item["source"] = CLASSICS_SOURCES[work]
    return item


CLASSICS_QUESTIONS = [
    _classic("《三国演义》", "“桃园三结义”的三人是？", ("刘备、关羽、张飞", "曹操、孙权、刘备", "诸葛亮、周瑜、鲁肃", "赵云、马超、黄忠"), "A", "easy", "桃园结义的三人是刘备、关羽和张飞。"),
    _classic("《三国演义》", "“三顾茅庐”中三次拜访诸葛亮的是谁？", ("曹操", "刘备", "孙权", "周瑜"), "B", "easy", "刘备为请诸葛亮出山，三次到隆中拜访。"),
    _classic("《三国演义》", "“温酒斩华雄”的人物是谁？", ("张飞", "赵云", "关羽", "吕布"), "C", "easy", "小说中关羽出战华雄，酒尚温时便已得胜归来。"),
    _classic("《三国演义》", "“草船借箭”主要表现了谁的智慧？", ("诸葛亮", "司马懿", "庞统", "徐庶"), "A", "moderate", "草船借箭是小说中表现诸葛亮谋略的著名情节。"),
    _classic("《三国演义》", "“煮酒论英雄”主要发生在曹操和谁之间？", ("关羽", "刘备", "孙权", "袁绍"), "B", "moderate", "曹操与刘备青梅煮酒，谈论天下英雄。"),
    _classic("《三国演义》", "“过五关斩六将”的人物是谁？", ("关羽", "张飞", "赵云", "黄忠"), "A", "moderate", "关羽为寻找刘备，小说中写他过五关斩六将。"),
    _classic("《三国演义》", "“七擒孟获”的主将是谁？", ("姜维", "诸葛亮", "魏延", "马超"), "B", "difficult", "诸葛亮南征时七擒七纵孟获，使其心服。"),
    _classic("《三国演义》", "赤壁之战中，曹操大军主要与哪一方联军交战？", ("袁绍与吕布", "孙权与刘备", "刘璋与张鲁", "司马懿与诸葛亮"), "B", "difficult", "赤壁之战的主要对阵双方是曹操大军和孙刘联军。"),

    _classic("《水浒传》", "绰号“花和尚”的好汉是谁？", ("林冲", "鲁智深", "武松", "杨志"), "B", "easy", "鲁智深出家后仍有豪侠性格，绰号“花和尚”。"),
    _classic("《水浒传》", "绰号“黑旋风”的好汉是谁？", ("李逵", "宋江", "吴用", "柴进"), "A", "easy", "李逵肤色黝黑、性情勇猛，绰号“黑旋风”。"),
    _classic("《水浒传》", "在景阳冈打虎的是谁？", ("鲁智深", "武松", "林冲", "燕青"), "B", "easy", "武松景阳冈打虎是小说中的著名情节。"),
    _classic("《水浒传》", "“风雪山神庙”是哪位人物的故事？", ("林冲", "宋江", "卢俊义", "花荣"), "A", "moderate", "林冲被逼迫陷害，在风雪山神庙后走上反抗道路。"),
    _classic("《水浒传》", "“智取生辰纲”的主要谋划者是谁？", ("公孙胜", "吴用", "晁盖", "阮小七"), "B", "moderate", "吴用绰号“智多星”，是智取生辰纲的主要谋划者。"),
    _classic("《水浒传》", "“拳打镇关西”的鲁提辖后来法名是什么？", ("鲁智深", "武松", "花荣", "史进"), "A", "moderate", "鲁提辖本名鲁达，出家后的法名是智深。"),
    _classic("《水浒传》", "梁山好汉通常合称多少将？", ("七十二将", "八十一将", "一百零八将", "一百二十将"), "C", "difficult", "梁山人物通常合称“一百单八将”，即一百零八将。"),
    _classic("《水浒传》", "宋江的著名绰号是？", ("及时雨", "智多星", "豹子头", "小李广"), "A", "difficult", "宋江常被称为“及时雨”；智多星是吴用，豹子头是林冲。"),

    _classic("《西游记》", "从花果山仙石中诞生的是谁？", ("猪八戒", "孙悟空", "沙悟净", "哪吒"), "B", "easy", "小说开篇写花果山仙石孕育出石猴，后来成为孙悟空。"),
    _classic("《西游记》", "孙悟空使用的兵器是？", ("九齿钉耙", "降妖宝杖", "如意金箍棒", "方天画戟"), "C", "easy", "孙悟空的兵器是从东海龙宫取得的如意金箍棒。"),
    _classic("《西游记》", "猪八戒的法名是？", ("悟空", "悟能", "悟净", "悟明"), "B", "easy", "唐僧给猪八戒取法名悟能；沙僧的法名是悟净。"),
    _classic("《西游记》", "“三打白骨精”的主要降妖者是谁？", ("孙悟空", "猪八戒", "沙悟净", "唐僧"), "A", "moderate", "白骨精三次变化，都被孙悟空识破。"),
    _classic("《西游记》", "“大闹天宫”的主要人物是谁？", ("二郎神", "牛魔王", "孙悟空", "哪吒"), "C", "moderate", "孙悟空因与天庭冲突而大闹天宫。"),
    _classic("《西游记》", "沙僧的法名是？", ("悟能", "悟净", "悟空", "悟真"), "B", "moderate", "沙僧受观音点化后，法名悟净。"),
    _classic("《西游记》", "白龙马原来是什么身份？", ("东海龙王", "西海龙王三太子", "泾河龙王", "南海龙女"), "B", "difficult", "白龙马原是西海龙王三太子，后来驮唐僧西行。"),
    _classic("《西游记》", "唐僧师徒西行取经的目的地通常称作？", ("蓬莱", "天竺", "长安", "昆仑"), "B", "difficult", "小说中师徒从东土大唐出发，前往西天、天竺取经。"),

    _classic("《红楼梦》", "这部小说还常被称为什么？", ("《石头记》", "《金瓶梅》", "《儒林外史》", "《镜花缘》"), "A", "easy", "《红楼梦》早期书名之一是《石头记》。"),
    _classic("《红楼梦》", "小说中的核心人物之一、随身佩玉的公子是谁？", ("贾琏", "贾宝玉", "薛蟠", "贾环"), "B", "easy", "贾宝玉是小说核心人物之一，出生时衔玉而来。"),
    _classic("《红楼梦》", "贾宝玉随身佩戴的玉叫作？", ("和氏璧", "通灵宝玉", "金锁", "玉如意"), "B", "easy", "贾宝玉佩戴的是“通灵宝玉”；薛宝钗佩有金锁。"),
    _classic("《红楼梦》", "“黛玉葬花”中的黛玉是？", ("林黛玉", "薛宝钗", "史湘云", "妙玉"), "A", "moderate", "黛玉葬花是林黛玉的重要情节，表现了她敏感细腻的性格。"),
    _classic("《红楼梦》", "贾府为元妃省亲修建、后来众姐妹居住的园子是？", ("怡红院", "潇湘馆", "大观园", "蘅芜苑"), "C", "moderate", "大观园为元妃省亲修建，后来成为宝玉和众姐妹生活的重要场所。"),
    _classic("《红楼梦》", "被称作“凤辣子”的人物是？", ("王熙凤", "贾母", "薛姨妈", "李纨"), "A", "moderate", "王熙凤精明能干、言语爽利，常被称作“凤辣子”。"),
    _classic("《红楼梦》", "小说重点描写的四大家族是？", ("贾、史、王、薛", "贾、林、刘、史", "王、赵、李、孙", "薛、林、史、秦"), "A", "difficult", "小说中常说的四大家族是贾、史、王、薛。"),
    _classic("《红楼梦》", "“元、迎、探、惜”分别指哪四位人物？", ("四位丫鬟", "贾府四春", "金陵四公子", "四位夫人"), "B", "difficult", "元春、迎春、探春、惜春合称“贾府四春”。"),
]


def _prepare(items: list[dict], grade_band: str) -> list[dict]:
    """复制并统一旧题库和原创题库的格式，不改动原始常量。"""
    prepared: list[dict] = []
    for item in items:
        row = dict(item)
        row["grade_band"] = grade_band
        if row["question"] == "16的算术平方根是？":
            # 修正题干后沿用原题号。
            from question_bank import question_id
            row["id"] = question_id(dict(row, question="√16的算术平方根是？"))
        prepared.append(normalise_question(row, grade_band))
    return prepared


from question_bank import merge_questions

FILE_QUESTION_BANKS, QUESTION_BANK_ERRORS = load_question_banks()
GRADE7_FILE_QUESTIONS = FILE_QUESTION_BANKS.get("grade_7_hebei", [])

GRADE7_MATH_QUESTIONS = [
    item
    for item in GRADE7_FILE_QUESTIONS
    if item["subject"] == "数学" and item.get("kind") != "placement"
]
GRADE7_ENGLISH_QUESTIONS = _prepare(ENGLISH_GRADE7_QUESTIONS, "grade_7_hebei")
GRADE7_CLASSICS_QUESTIONS = _prepare(
    CLASSICS_QUESTIONS + EXTRA_CLASSICS_QUESTIONS,
    "grade_7_hebei",
)
PLACEMENT_QUESTIONS = _prepare(PLACEMENT_GRADE7_QUESTIONS, "grade_7_hebei")

QUESTIONS: dict[str, list[dict]] = {
    "grade_7_hebei": merge_questions(
        GRADE7_ENGLISH_QUESTIONS, GRADE7_CLASSICS_QUESTIONS, GRADE7_FILE_QUESTIONS
    ),
    "grade_8_hebei": merge_questions(_prepare(
        MATH_QUESTIONS
        + ENGLISH_QUESTIONS
        + CLASSICS_QUESTIONS
        + EXTRA_CLASSICS_QUESTIONS,
        "grade_8_hebei",
    ), FILE_QUESTION_BANKS.get("grade_8_hebei", [])),
}
