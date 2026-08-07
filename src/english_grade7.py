"""河北初一通用课标版原创英语题库（150题）。"""
from __future__ import annotations

from typing import Iterable


SOURCE = "QuizLock原创·河北初一通用课标版"


def _section(
    code: str,
    topic: str,
    difficulty: str,
    rows: Iterable[tuple[str, str, str, str, str, str]],
) -> list[dict]:
    questions: list[dict] = []
    for index, (question, correct, wrong1, wrong2, wrong3, explanation) in enumerate(rows, 1):
        answer_index = (index - 1) % 4
        choices = [wrong1, wrong2, wrong3]
        choices.insert(answer_index, correct)
        questions.append(
            {
                "id": f"eng-g7-{code}-{index:02d}",
                "grade_band": "grade_7_hebei",
                "subject": "英语",
                "difficulty": difficulty,
                "kind": "practice",
                "topic": topic,
                "source": SOURCE,
                "question": question,
                "choices": choices,
                "answer": "ABCD"[answer_index],
                "explanation": explanation,
            }
        )
    return questions


BE_AND_PRONOUNS = _section("be", "be动词与人称代词", "easy", [
    ("I ___ a student in Grade Seven.", "am", "is", "are", "be", "主语I与be动词am搭配。"),
    ("My parents ___ both teachers.", "are", "am", "is", "be", "My parents是复数，be动词用are。"),
    ("This ___ my new English book.", "is", "am", "are", "be", "This是单数指示代词，be动词用is。"),
    ("—Are you from Hebei? —Yes, ___ am.", "I", "you", "he", "we", "问句主语是you，回答自己时用I am。"),
    ("Lucy is my friend. ___ is thirteen.", "She", "He", "It", "They", "Lucy是女孩姓名，用人称代词She。"),
    ("Tom and I are classmates. ___ are in Class Two.", "We", "They", "You", "He", "Tom and I表示“我们”，用We。"),
    ("That is Mr Li. ___ is our maths teacher.", "He", "She", "It", "They", "Mr Li指男性，用He。"),
    ("These books are new. ___ are on the desk.", "They", "It", "He", "She", "These books是复数，用They。"),
    ("—Is this your ruler? —No, ___ isn't.", "it", "this", "that", "he", "用it代替前文的单数物品this ruler。"),
    ("You and Jack ___ good at football.", "are", "is", "am", "be", "You and Jack是复数主语，be动词用are。"),
])

SIMPLE_PRESENT = _section("present", "一般现在时", "easy", [
    ("Li Ming usually ___ to school at 7:20.", "goes", "go", "going", "went", "主语Li Ming是第三人称单数，一般现在时用goes。"),
    ("We ___ English every morning.", "read", "reads", "reading", "readed", "主语We是复数，一般现在时用动词原形read。"),
    ("My sister ___ TV on school nights.", "doesn't watch", "don't watch", "isn't watch", "not watches", "第三人称单数否定式用doesn't加动词原形。"),
    ("___ your father work in a hospital?", "Does", "Do", "Is", "Are", "主语your father是第三人称单数，一般疑问句用Does。"),
    ("The sun ___ in the east.", "rises", "rise", "is rising", "rose", "客观事实用一般现在时，单数主语后用rises。"),
    ("They often ___ basketball after class.", "play", "plays", "played", "are play", "主语They后用动词原形play。"),
    ("My dog ___ meat very much.", "likes", "like", "liking", "is like", "My dog是第三人称单数，动词用likes。"),
    ("—What time ___ she get up? —At six.", "does", "do", "is", "has", "特殊疑问句中第三人称单数借助does，后接get原形。"),
    ("Jack never ___ late for school.", "arrives", "arrive", "arrived", "arriving", "Jack是第三人称单数，表示习惯用arrives。"),
    ("Water ___ at 100℃.", "boils", "boil", "boiled", "is boiling", "科学事实使用一般现在时，Water作单数，动词用boils。"),
])

PRESENT_CONTINUOUS = _section("continuous", "现在进行时", "easy", [
    ("Look! The boys ___ football on the playground.", "are playing", "play", "plays", "played", "Look提示动作正在发生，复数主语用are playing。"),
    ("Listen! Someone ___ in the next room.", "is singing", "sings", "sing", "sang", "Listen提示现在进行时，someone按单数处理。"),
    ("I ___ my homework now.", "am doing", "do", "does", "did", "now提示现在进行时，I与am doing搭配。"),
    ("Mum ___ dinner at the moment.", "is cooking", "cooks", "cook", "cooked", "at the moment表示此刻，使用is cooking。"),
    ("They ___ a class meeting now.", "are having", "have", "has", "had", "now提示现在进行时，They后用are having。"),
    ("—What are you doing? —I ___ a letter.", "am writing", "write", "writes", "wrote", "回答正在做的事情，用am writing。"),
    ("The baby ___, so please be quiet.", "is sleeping", "sleeps", "sleep", "slept", "“请安静”说明婴儿正在睡觉，用is sleeping。"),
    ("We ___ for the bus right now.", "are waiting", "wait", "waited", "waits", "right now提示现在进行时，We后用are waiting。"),
    ("Is Kate ___ a picture now?", "drawing", "draw", "draws", "drew", "现在进行时一般疑问句为Is Kate drawing...?"),
    ("The students aren't ___ in the classroom now.", "talking", "talk", "talked", "talks", "aren't后接现在分词talking构成现在进行时。"),
])

SIMPLE_PAST = _section("past", "一般过去时", "moderate", [
    ("We ___ the museum last Sunday.", "visited", "visit", "visits", "are visiting", "last Sunday提示一般过去时，visit变为visited。"),
    ("Tom ___ a kite in the park yesterday.", "flew", "flies", "fly", "is flying", "yesterday提示一般过去时，fly的过去式是flew。"),
    ("I ___ at home last night.", "was", "am", "is", "were", "主语I在一般过去时中与was搭配。"),
    ("They ___ very happy at the party.", "were", "was", "are", "is", "They是复数，一般过去时be动词用were。"),
    ("Did you ___ your grandparents last weekend?", "see", "saw", "seen", "seeing", "Did后面的实义动词必须用原形see。"),
    ("Lucy didn't ___ breakfast this morning.", "have", "had", "has", "having", "didn't后接动词原形have。"),
    ("My father ___ me a story yesterday evening.", "told", "tells", "tell", "is telling", "yesterday evening提示过去时，tell的过去式是told。"),
    ("Where ___ you go during the holiday?", "did", "do", "does", "are", "询问过去发生的事情用did，后接go原形。"),
    ("The children ___ some photos on the farm.", "took", "take", "takes", "taking", "描述过去活动用took，take的过去式为took。"),
    ("It ___ rainy yesterday, so we stayed inside.", "was", "is", "were", "be", "yesterday提示过去时，It后用was。"),
])

NOUNS_ARTICLES = _section("nouns", "名词、冠词与复数", "easy", [
    ("There is ___ apple on the table.", "an", "a", "the", "some", "apple以元音音素开头，表示一个时用an。"),
    ("My uncle is ___ English teacher.", "an", "a", "the", "/", "English以元音音素开头，职业前用an。"),
    ("We have lunch at ___ school.", "/", "a", "an", "the", "at school表示“在学校”，school前通常不用冠词。"),
    ("The plural form of 'child' is ___.", "children", "childs", "childes", "childrens", "child是不规则名词，复数形式是children。"),
    ("There are three ___ in the box.", "tomatoes", "tomatos", "tomato", "tomatoies", "tomato的复数通常加-es，写作tomatoes。"),
    ("Two ___ are talking under the tree.", "women", "womans", "woman", "womens", "woman的复数是不规则形式women。"),
    ("I brush my ___ twice a day.", "teeth", "tooths", "tooth", "teeths", "tooth的复数是不规则形式teeth。"),
    ("This pair of shoes ___ mine.", "is", "are", "am", "be", "主语中心词是单数pair，所以be动词用is。"),
    ("Please give me two ___ of bread.", "pieces", "piece", "piecees", "pieceses", "bread不可数，可用two pieces of bread计量。"),
    ("___ Great Wall is famous around the world.", "The", "A", "An", "/", "独一无二的专有建筑名称the Great Wall前用the。"),
])

QUANTIFIERS = _section("quantity", "数量词与不定代词", "moderate", [
    ("There isn't ___ milk in the fridge.", "much", "many", "a few", "several", "milk不可数，否定句中用much。"),
    ("How ___ students are there in your class?", "many", "much", "little", "any", "students是可数名词复数，询问数量用How many。"),
    ("We have only ___ time left. Hurry up!", "a little", "a few", "many", "few", "time不可数，表示“还有一点”用a little。"),
    ("There are ___ apples in the basket, so we need to buy some.", "few", "little", "much", "a little", "apples可数且语意为“几乎没有”，用few。"),
    ("Would you like ___ water?", "some", "any", "many", "few", "表示希望得到肯定回答的建议或请求中常用some。"),
    ("I can't find my pen ___.", "anywhere", "somewhere", "everywhere", "nowhere", "否定句中表示“任何地方”用anywhere。"),
    ("___ in our class has a school card.", "Everyone", "Everything", "Everywhere", "Someone", "表示班级中每个人用Everyone。"),
    ("Both books are interesting. You can choose ___ of them.", "either", "neither", "all", "none", "两本中任意一本用either。"),
    ("There is ___ wrong with my bike. It works well.", "nothing", "something", "anything", "everything", "后句说自行车正常，说明没有问题，用nothing。"),
    ("___ of the two answers is correct; both are wrong.", "Neither", "Either", "Both", "All", "两者都不符合用Neither。"),
])

PREPOSITIONS = _section("prepositions", "时间和地点介词", "easy", [
    ("We have a music class ___ Monday afternoon.", "on", "in", "at", "for", "具体某天的上午、下午或晚上前用on。"),
    ("My birthday is ___ July.", "in", "on", "at", "from", "月份前使用介词in。"),
    ("The first class begins ___ 8:00.", "at", "in", "on", "by", "具体钟点前使用介词at。"),
    ("The cat is hiding ___ the table.", "under", "between", "during", "from", "猫藏在桌子下面，用under。"),
    ("The bank is ___ the library and the post office.", "between", "among", "through", "during", "在两个地点之间用between。"),
    ("There is a map ___ the wall.", "on", "in", "at", "under", "地图贴在墙的表面，用on the wall。"),
    ("Our classroom is ___ the second floor.", "on", "in", "at", "to", "表示在某一楼层用on。"),
    ("The students walked ___ the bridge carefully.", "across", "through", "between", "inside", "从桥的一边到另一边用across。"),
    ("The train goes ___ a long tunnel.", "through", "across", "over", "beside", "从隧道内部穿过用through。"),
    ("Hebei is ___ the north of China.", "in", "on", "at", "from", "河北位于中国内部的北方，用in the north of。"),
])

MODALS = _section("modals", "情态动词与祈使句", "moderate", [
    ("You ___ finish your homework before playing games.", "must", "may", "could", "might", "must表示明确的责任或要求。"),
    ("___ I use your dictionary, please?", "May", "Must", "Should", "Need", "May I...?用于礼貌请求许可。"),
    ("You ___ run in the hallway. It's dangerous.", "mustn't", "needn't", "could", "may", "mustn't表示禁止。"),
    ("We ___ be quiet in the library.", "should", "shouldn't", "can", "might", "在图书馆保持安静是一项应遵守的规则，用should。"),
    ("—Can your sister swim? —Yes, she ___.", "can", "does", "is", "swims", "Can开头的一般疑问句用can回答。"),
    ("You look tired. You ___ go to bed early.", "should", "mustn't", "can't", "may not", "should表示建议。"),
    ("___ open the window. It's very cold outside.", "Don't", "Not", "No", "Doesn't", "否定祈使句以Don't加动词原形开头。"),
    ("Please ___ your name on the paper.", "write", "writes", "writing", "wrote", "肯定祈使句以动词原形write开头。"),
    ("Students ___ bring phones into this exam room.", "mustn't", "don't have to", "can", "should", "考试室禁止带手机，用mustn't。"),
    ("We ___ help our parents with housework.", "should", "shouldn't", "mustn't", "can't", "帮助父母做家务是合理建议，用should。"),
])

THERE_BE_HAVE = _section("therebe", "there be与have/has", "easy", [
    ("There ___ a book and two pens on the desk.", "is", "are", "have", "has", "there be遵循就近原则，a book是单数，用is。"),
    ("There ___ two pens and a book on the desk.", "are", "is", "has", "be", "离be最近的two pens是复数，用are。"),
    ("My school ___ a large playground.", "has", "have", "there is", "there are", "主语My school是单数，表示拥有用has。"),
    ("We ___ three science lessons every week.", "have", "has", "are", "there are", "主语We后用have。"),
    ("___ there any water in the bottle?", "Is", "Are", "Has", "Have", "water不可数，there be疑问句用Is there。"),
    ("There aren't ___ students in the classroom now.", "any", "some", "much", "a little", "否定句中修饰复数students用any。"),
    ("How many books ___ there on the shelf?", "are", "is", "have", "has", "books是复数，How many...are there...?"),
    ("There ___ a football match tomorrow.", "will be", "will have", "is have", "has", "there be的一般将来时形式是there will be。"),
    ("Jack ___ blue eyes and short hair.", "has", "have", "is", "there is", "Jack是第三人称单数，表示拥有用has。"),
    ("There ___ some bread on the plate.", "is", "are", "have", "has", "bread不可数，there be结构用is。"),
])

ADJECTIVES_ADVERBS = _section("adjectives", "形容词、副词与频率", "moderate", [
    ("The soup tastes ___.", "delicious", "deliciously", "deliciousness", "more deliciously", "taste是感官系动词，后接形容词delicious。"),
    ("Tom runs very ___.", "quickly", "quick", "quicker", "quickness", "修饰动词runs要用副词quickly。"),
    ("My grandfather is ___ healthy because he exercises every day.", "usually", "never", "hardly", "not", "每天锻炼说明通常很健康，用usually符合语境。"),
    ("I ___ eat junk food because it is unhealthy.", "seldom", "always", "often", "usually", "因为不健康，所以“很少”吃，用seldom。"),
    ("This maths problem is ___ for me. I can do it alone.", "easy", "easily", "difficulty", "hardly", "is后需要形容词作表语，且能独立完成说明easy。"),
    ("Please speak ___. The baby is sleeping.", "quietly", "quiet", "loud", "loudness", "修饰speak用副词quietly。"),
    ("The girl looks ___ in her new dress.", "beautiful", "beautifully", "beauty", "more beautifully", "look是系动词，后接形容词beautiful。"),
    ("—How often do you read? —___ a day.", "Twice", "Two", "Second", "Double", "表示“一天两次”用Twice a day。"),
    ("He is a ___ driver and he drives ___.", "careful; carefully", "carefully; careful", "careful; careful", "carefully; carefully", "driver前用形容词careful，修饰drives用副词carefully。"),
    ("It is raining ___. Take an umbrella.", "heavily", "heavy", "heavier", "heaviness", "修饰raining用副词heavily。"),
])

QUESTION_WORDS = _section("questions", "特殊疑问句", "easy", [
    ("—___ is your English teacher? —Ms Wang.", "Who", "What", "Where", "When", "询问人物用Who。"),
    ("—___ do you go to school? —By bike.", "How", "What", "Why", "Who", "询问交通方式用How。"),
    ("—___ is your schoolbag? —It's on the chair.", "Where", "When", "Whose", "How", "询问地点用Where。"),
    ("—___ do you like pandas? —Because they are cute.", "Why", "When", "Which", "How many", "because回答原因，问句用Why。"),
    ("—___ milk do you need? —Two bottles.", "How much", "How many", "How often", "How long", "milk不可数，询问数量用How much。"),
    ("—___ books did you buy? —Three.", "How many", "How much", "How far", "How soon", "books可数，询问数量用How many。"),
    ("—___ is it from your home to school? —Two kilometres.", "How far", "How long", "How often", "How old", "询问距离用How far。"),
    ("—___ does the class last? —Forty minutes.", "How long", "How far", "How soon", "How many", "询问持续时间用How long。"),
    ("—___ is that red coat? —It's Mary's.", "Whose", "Who", "Which", "What", "询问物品归属用Whose。"),
    ("—___ subject do you prefer, maths or English? —English.", "Which", "What time", "Where", "How", "在给定范围中选择用Which。"),
])

VERB_PATTERNS = _section("patterns", "常用动词搭配", "moderate", [
    ("I enjoy ___ books after school.", "reading", "read", "to readed", "reads", "enjoy后接动名词，enjoy doing sth.。"),
    ("My mother wants ___ some vegetables.", "to buy", "buying", "buys", "bought", "want后接不定式，want to do sth.。"),
    ("Let's ___ basketball after class.", "play", "playing", "to play", "played", "Let's后接动词原形。"),
    ("Would you like ___ with us?", "to come", "coming", "come", "came", "Would you like to do sth.?表示邀请。"),
    ("He is good at ___ pictures.", "drawing", "draw", "to draw", "draws", "be good at中at是介词，后接动名词。"),
    ("Thank you for ___ me with English.", "helping", "help", "to help", "helped", "介词for后接动名词helping。"),
    ("It takes me twenty minutes ___ to school.", "to walk", "walking", "walk", "walked", "It takes sb. time to do sth.是固定句型。"),
    ("Remember ___ the door when you leave.", "to close", "closing", "close", "closed", "remember to do表示记得去做尚未完成的事。"),
    ("The teacher asked us ___ loudly in class.", "not to talk", "don't talk", "not talk", "not talking", "ask sb. not to do sth.表示要求某人不要做某事。"),
    ("Why not ___ your teacher for help?", "ask", "asking", "to ask", "asked", "Why not后接动词原形。"),
])

CONJUNCTIONS = _section("links", "连词与固定短语", "moderate", [
    ("I stayed at home ___ it was raining heavily.", "because", "but", "or", "so", "后半句说明原因，用because。"),
    ("The box is small, ___ it is very heavy.", "but", "and", "so", "because", "small与heavy形成转折，用but。"),
    ("Hurry up, ___ you will miss the bus.", "or", "and", "because", "although", "“快点，否则会错过”使用祈使句＋or。"),
    ("Lucy was ill, ___ she didn't go to school.", "so", "because", "but", "if", "生病导致没上学，表示结果用so。"),
    ("You can read a book ___ listen to music.", "or", "because", "so", "although", "表示两种选择用or。"),
    ("___ he is young, he can cook well.", "Although", "Because", "So", "Or", "前后构成让步关系，用Although。"),
    ("If it ___ tomorrow, we will stay at home.", "rains", "will rain", "rained", "is rain", "真实条件句遵循主将从现，if从句用一般现在时。"),
    ("Neither Tom nor his friends ___ late.", "are", "is", "was", "be", "neither...nor遵循就近原则，friends是复数，用are。"),
    ("Both my sister and I ___ music.", "like", "likes", "liking", "is like", "both...and连接的主语是复数，动词用原形like。"),
    ("He went to bed early ___ get enough sleep.", "in order to", "because of", "so", "but", "后接动词原形并表示目的，用in order to。"),
])

DIALOGUES = _section("dialogue", "日常交际", "moderate", [
    ("—How are you today? —___.", "I'm fine, thank you", "You're welcome", "See you", "That's right", "How are you?询问身体或近况，可回答I'm fine, thank you。"),
    ("—Thank you for your help. —___.", "You're welcome", "Never ask", "That's a pity", "Good idea", "回应感谢常用You're welcome。"),
    ("—Would you like some juice? —___. I'm thirsty.", "Yes, please", "No, I don't", "Yes, I do", "No problem", "接受饮料邀请用Yes, please。"),
    ("—I'm sorry I'm late. —___. Please sit down.", "That's all right", "You're welcome", "Good luck", "Well done", "回应道歉可用That's all right。"),
    ("—What about going for a walk? —___.", "Good idea", "It doesn't matter", "Here you are", "Not at all", "对建议表示赞同用Good idea。"),
    ("—Could you help me carry the box? —___.", "Of course", "That's a pity", "No thanks", "I don't know", "答应别人的请求可用Of course。"),
    ("—Happy birthday, Li Hua! —___.", "Thank you", "The same to you", "You're right", "Excuse me", "收到生日祝福应表示感谢。"),
    ("—What's the weather like today? —___.", "It's sunny", "It's Monday", "It's five o'clock", "It's red", "询问天气应回答天气状况。"),
    ("—May I speak to Jack? —___.", "This is Jack speaking", "I am Jack", "Who are you", "Jack is me", "电话中自我介绍常用This is...speaking。"),
    ("—I have a bad cold. —___.", "You should see a doctor", "Congratulations", "Have a good trip", "Sounds great", "对方生病时应给出就医建议。"),
])

READING = _section("reading", "短文阅读", "difficult", [
    ("Read: Amy walks to school every day because her home is only five minutes away. Why does Amy walk to school?", "Her home is near the school", "She has no bicycle", "She dislikes buses", "Her parents ask her to", "原文说她家离学校仅五分钟，说明距离很近。"),
    ("Read: Ben wanted to play football, but the heavy rain kept him indoors. What stopped Ben from playing football?", "The heavy rain", "His homework", "A bad cold", "His parents", "原文明确说heavy rain使他留在室内。"),
    ("Read: The library opens at 9:00 and closes at 17:00. It is 16:30 now. How long can Lily stay?", "Thirty minutes", "Fifteen minutes", "One hour", "Two hours", "从16:30到17:00还有30分钟。"),
    ("Read: Mike fed the dog before breakfast and then cleaned its house. What did Mike do first?", "He fed the dog", "He had breakfast", "He cleaned the house", "He walked the dog", "before breakfast及then表明先喂狗，后清理狗窝。"),
    ("Read: Anna borrowed a history book on Tuesday and must return it in seven days. When should she return it?", "Next Tuesday", "This Friday", "Next Monday", "Next Wednesday", "星期二之后七天仍是下周星期二。"),
    ("Read: David saved ten yuan each week for five weeks to buy a gift. How much did he save?", "Fifty yuan", "Fifteen yuan", "Forty yuan", "Sixty yuan", "每周10元，五周共10×5＝50元。"),
    ("Read: Kate usually takes Bus 12, but today she rode her bike because the bus was late. How did she travel today?", "By bike", "By bus", "On foot", "By car", "原文说今天她因公交晚点而骑自行车。"),
    ("Read: The blue T-shirt is cheaper than the red one, but the red one is larger. Which T-shirt costs less?", "The blue one", "The red one", "They cost the same", "The passage doesn't say", "cheaper表示价格更低，所以蓝色T恤更便宜。"),
    ("Read: Sam finished his homework before he turned on the computer. What can we learn?", "Sam did his homework first", "Sam played before studying", "Sam didn't use the computer", "Sam forgot his homework", "before说明打开电脑之前已经完成作业。"),
    ("Read: The school art show needs students who can draw or take photos. Jenny is good at taking photos. What can Jenny do for the show?", "Take photos", "Sing songs", "Play basketball", "Cook meals", "Jenny擅长摄影，正符合艺术展需要。"),
])


ENGLISH_GRADE7_QUESTIONS = (
    BE_AND_PRONOUNS
    + SIMPLE_PRESENT
    + PRESENT_CONTINUOUS
    + SIMPLE_PAST
    + NOUNS_ARTICLES
    + QUANTIFIERS
    + PREPOSITIONS
    + MODALS
    + THERE_BE_HAVE
    + ADJECTIVES_ADVERBS
    + QUESTION_WORDS
    + VERB_PATTERNS
    + CONJUNCTIONS
    + DIALOGUES
    + READING
)
