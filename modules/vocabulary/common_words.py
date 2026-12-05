"""Palabras comunes del ingles de clase (A1 a B1).

Solo sirven como opciones al confirmar una palabra parecida: si el docente dijo
"world" y el reconocedor oyo "work", "world" tiene que estar entre las opciones
aunque nadie la haya guardado todavia. No se usan para nada mas.
"""

_TEXT = """
about above across act add afraid after afternoon again age ago agree air all
almost alone along already also always angry animal another answer any apple
arm around arrive art ask baby back bad bag ball banana band bank bath beach
bean bear beautiful because bed bedroom beer before begin behind believe bell
belt best better between bicycle big bike bird birthday bit black blood blue
boat body book boot born borrow boss bottle bowl box boy bread break breakfast
bridge bring brother brown brush build burn bus busy butter buy cake call
camera camp can candle cap car card care carry cart cat catch chair chance
change cheap cheese chicken child children chocolate choose church circle city
class clean clear clever climb clock close cloud coat coffee cold collect
color come cook cool corner cost cotton count country course cousin cow crazy
cream cross cry cup cut dance danger dark daughter day dead dear decide deep
desk dictionary die different difficult dinner dirty dish doctor dog doll
door down draw dream dress drink drive drop dry duck during each ear early
earth east easy eat egg eight elephant else empty end enemy engine enjoy enough
enter evening every exam example excited eye face fact fall family famous far
farm fast fat father fear feel few field fight fill film find fine finger
finish fire first fish five fix flag flat floor flower fly follow food foot
forest forget fork four free friend frog front fruit full fun funny future
game garden gate gift girl give glass go goat gold good grass great green
ground group grow guess guitar hair half hall hand happen happy hard hat hate
have head hear heart heavy hello help here hide high hill history hobby hold
hole holiday home honey hope horse hospital hot hotel hour house how hungry
hurry husband ice idea important island jacket job join joke juice jump key
kick kid kill kind king kitchen knee knife know lady lake lamp land language
large last late laugh lazy leaf learn leave left leg lemon lesson letter
library lie life light like line lion lip list listen little live long look
lose lot loud love low lunch machine mail make man many map market marry
matter maybe meal mean meat meet melon milk mind minute mirror miss mix money
monkey month moon more morning mother mountain mouse mouth move movie much
music name narrow near neck need neighbor never new news next nice night nine
noise noon north nose note nothing now number nurse ocean off office often oil
old one only open orange other out over page paint pair pants paper parent
park part party pass past pay peace pen pencil people pepper person phone
photo piano pick picture piece pig pink place plan plane plant plate play
please pocket point police poor potato pour power pretty price prize problem
pull puppy push put queen question quick quiet rabbit race rain read ready
real red remember rest rice rich ride right ring river road rock roof room
rose round rule run sad safe sail salad salt same sand sauce say school
science sea season seat second see sell send seven shake shape share sheep
shelf ship shirt shoe shop short shoulder show shy sick side sign silver sing
sister sit six size skin skirt sky sleep slow small smell smile smoke snake
snow soap sock soft some son song soon sorry sound soup south space speak
special spell spend spoon sport spring square stair stamp stand star start
station stay steal step stick stone stop store storm story straight street
strong student study subject sugar summer sun sunny sure sweet swim table take
talk tall taste tea teach team tell ten tent test thank thick thin thing think
thirsty three throw ticket tie tiger time tired today toe together tomorrow
tonight tooth top touch tour towel town toy train travel tree trip trouble
truck true try turn twelve twin two ugly umbrella uncle under understand
until use usual vegetable very village visit voice wait wake walk wall want
warm wash waste watch water wave way weak wear weather week welcome west wet
whale what wheel when where which white who why wide wife wild win wind
window wine winter wish with woman wonder wood word work world worry write
wrong yard year yellow yes yesterday young zebra zero zoo
"""

COMMON_WORDS = tuple(dict.fromkeys(_TEXT.split()))
