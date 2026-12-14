"""Common words (4+ letters) that should never win "word of the year"."""

UZ = """
bilan uchun lekin ammo yoki agar endi hali ham hamma barcha bugun ertaga kecha keyin oldin
qachon qayerda qanday nega nima nimaga kim kimga mana shunday bunday shuning shu yerda
bormi yoqmi kerak mumkin bo'ladi bo'lsa bo'lib bo'lgan bo'ldi emas edi ekan ekanmi uchun
menga senga sizga unga bizga ularga meni seni sizni uni bizni ularni mening sening sizning
uning bizning ularning o'zi o'zim o'zing o'zingiz hammasi hech narsa biror nimadir ozgina
juda yana xuddi faqat albatta balki chunki shuncha qancha qani mayli rahmat raxmat salom
assalomu alaykum xayr yaxshi hozir ertalab kechqurun bo'pti bopti ha'a xop xo'p okey
""".split()

RU = """
этот эта это эти того тому чтобы когда тоже также если очень было были будет будут есть
нету можно нужно надо просто только уже ещё еще меня тебя себя тебе мне него нее неё
нему ними вами нами всех всем всё все весь вся сейчас потом тогда здесь там тут даже
вообще потому почему зачем какой какая какие который которая которые такой такая такие
спасибо привет пока хорошо ладно давай давайте сегодня завтра вчера через после перед
""".split()

EN = """
that this with have from they will would there their what about which when make like
just know take than then them some could your into time very also because been were
does doing done here only well even want okay yeah yes thanks thank hello good today
tomorrow yesterday really still should these those where while after before
""".split()

STOPWORDS = frozenset(UZ + RU + EN)
