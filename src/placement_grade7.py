"""河北初一通用版首次使用的20题入学水平测试。"""
from __future__ import annotations


def _question(
    number: int,
    subject: str,
    topic: str,
    question: str,
    choices: list[str],
    answer: str,
    explanation: str,
) -> dict:
    prefix = "math" if subject == "数学" else "english"
    return {
        "id": f"placement-g7-{prefix}-{number:02d}",
        "grade_band": "grade_7_hebei",
        "subject": subject,
        "difficulty": "easy" if number <= 4 else "moderate",
        "kind": "placement",
        "topic": topic,
        "source": "QuizLock原创·河北初一入学水平测试",
        "question": question,
        "choices": choices,
        "answer": answer,
        "explanation": explanation,
    }


PLACEMENT_GRADE7_QUESTIONS = [
    _question(1, "数学", "整数运算", "计算：-8+13的结果是（ ）。", ["-21", "-5", "5", "21"], "C", "异号两数相加，用较大绝对值减较小绝对值，结果取13的正号，得5。"),
    _question(2, "数学", "分数运算", "计算：3/4-1/2的结果是（ ）。", ["1/4", "1/2", "2/3", "5/4"], "A", "1/2化为2/4，所以3/4-2/4=1/4。"),
    _question(3, "数学", "小数运算", "2.5×0.4的结果是（ ）。", ["0.1", "1", "10", "100"], "B", "25×4=100，再从积的右边点出两位小数，得到1.00。"),
    _question(4, "数学", "百分数", "一件商品原价200元，打八折后的价格是（ ）。", ["40元", "80元", "160元", "180元"], "C", "八折表示原价的80%，200×80%=160元。"),
    _question(5, "数学", "代数式", "当x=3时，2x+1的值是（ ）。", ["5", "6", "7", "8"], "C", "把x=3代入，2×3+1=7。"),
    _question(6, "数学", "一元一次方程", "方程3x-2=10的解是（ ）。", ["x=2", "x=3", "x=4", "x=6"], "C", "两边先加2得3x=12，再除以3得x=4。"),
    _question(7, "数学", "几何", "一个三角形的两个内角分别为50°和60°，第三个内角是（ ）。", ["60°", "70°", "80°", "90°"], "B", "三角形内角和为180°，第三角为180°-50°-60°=70°。"),
    _question(8, "数学", "周长与面积", "长方形长8厘米、宽5厘米，它的面积是（ ）。", ["13平方厘米", "26平方厘米", "40平方厘米", "80平方厘米"], "C", "长方形面积=长×宽=8×5=40平方厘米。"),
    _question(9, "数学", "比例", "如果a:b=2:3，且a=10，那么b等于（ ）。", ["12", "15", "18", "20"], "B", "a从2份变为10，扩大5倍，b也扩大5倍，3×5=15。"),
    _question(10, "数学", "数据统计", "数据2、4、4、6、9的众数是（ ）。", ["2", "4", "5", "9"], "B", "4出现2次，其他数只出现1次，所以众数是4。"),
    _question(1, "英语", "be动词", "My parents ___ teachers.", ["am", "is", "are", "be"], "C", "主语My parents是复数，be动词用are。"),
    _question(2, "英语", "人称代词", "Tom is my friend. ___ is thirteen.", ["He", "She", "It", "They"], "A", "Tom是男孩姓名，作主语用He。"),
    _question(3, "英语", "一般现在时", "Lily usually ___ to school by bike.", ["go", "goes", "going", "went"], "B", "usually表示一般现在时，Lily是第三人称单数，动词用goes。"),
    _question(4, "英语", "名词复数", "There are three ___ on the desk.", ["book", "books", "bookes", "a book"], "B", "three后接可数名词复数，book的复数是books。"),
    _question(5, "英语", "疑问词", "—___ is your English teacher? —Ms Li.", ["What", "Where", "Who", "When"], "C", "回答是人物Ms Li，询问“谁”用Who。"),
    _question(6, "英语", "现在进行时", "Look! The boys ___ football.", ["play", "plays", "are playing", "played"], "C", "Look提示现在正在发生，主语为复数，用are playing。"),
    _question(7, "英语", "一般过去时", "We ___ the museum last Sunday.", ["visit", "visits", "visited", "visiting"], "C", "last Sunday表示过去时间，visit的过去式是visited。"),
    _question(8, "英语", "介词", "The cat is ___ the box, so you cannot see it.", ["in", "on", "under", "behind"], "A", "看不见且在盒子内部，应使用介词in。"),
    _question(9, "英语", "情景交际", "—How are you? —___", ["I'm fine, thank you.", "I'm thirteen.", "It's Monday.", "Good night."], "A", "How are you?询问近况，常用I'm fine, thank you.回答。"),
    _question(10, "英语", "阅读理解", "Mike gets up at 6:30 and leaves home at 7:10. He walks to school for twenty minutes. When does he arrive at school?", ["At 6:50.", "At 7:10.", "At 7:20.", "At 7:30."], "D", "7:10出发，步行20分钟，到校时间是7:30。"),
]
