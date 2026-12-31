"""Candidate traffic for Pixel Town — vehicles that drive down Main Street.

    python3 render_vehicles.py     # -> shots_vehicles/*.png

This is the street-level answer to Pixel City's fly-bys: every so often
something crosses the frame. Aircraft over a small town were declined, and
rightly — but a car going past the shops is what Main Street actually does.

Sprites are stored the way the fly-bys are, as rows of characters with one
character per pixel, so porting to C is a transcription rather than a redraw.
Rows are padded automatically, so the art can be ragged in the source.

    Legend — fixed
      .  transparent      K black          g dark grey     G light grey
      W  white            S chrome/silver  C glass
      R  red              r dark red       O orange        Y yellow
      B  blue             b dark blue      N green         n dark green
      T  tan              L  headlight (glows, and throws a beam after dark)

    Legend — recolourable
      A  body             a  body shadow   H  body highlight (A, one level up)

TRUCKS ARE SQUARE, CARS ARE LOW. Every box-bodied vehicle carries its body up
to the top row with flat vertical sides and no tapered corners, and the box
stands proud of the cab. Cars keep their tapered roofs and stay low, which is
the whole contrast.

VARIANTS COME FROM RECOLOURING, NOT FROM MORE ART. A sedan drawn six times in
six colours is six times the flash for one silhouette. Instead the civilian
bodies use the A/a slots and a COLOURWAYS table swaps them, which is how it
would work on the watch too: one sprite, a two-entry palette, and the same
sedan is a different car each time it comes past. Twenty-nine civilian variants
here cost seven sprites.

Service vehicles are NOT recoloured — a green ambulance or a purple school bus
is worse than no variety at all, so those carry fixed colours and earn their
variety from distinct silhouettes instead (pumper vs ladder, boom vs flatbed).

SCALE COMES FROM THE SHOP DOORS. A door on emery is 21px tall, so a car is 13
and a truck is 17-19. The first set was capped at 11 rows for everything, on
the reasoning that only ~11px is clear between the shopfronts and the
sunrise/sunset row. That is only a limit on how far DOWN a vehicle may go: the
baseline stays at STREET_Y - 1 so the chrome never covers the wheels, but a
vehicle at the kerb is in front of the shops and may stand up against their
glass, which is what makes it look the right size.

Everything faces LEFT, so a crossing runs right to left, matching the fly-bys.
"""

# ---------------------------------------------------------------- palette ---
COLOURS = {
    'K': (0, 0, 0),        'g': (85, 85, 85),     'G': (170, 170, 170),
    'W': (255, 255, 255),  'S': (170, 170, 170),  'C': (85, 170, 255),
    'R': (255, 0, 0),      'r': (170, 0, 0),      'O': (255, 170, 0),
    'Y': (255, 255, 0),    'B': (0, 85, 170),     'b': (0, 0, 170),
    'N': (0, 170, 0),      'n': (0, 85, 0),       'T': (170, 85, 0),
    'L': (255, 255, 170),
}

# name -> (body, body shadow). Every value is on Pebble's 4-level palette.
COLOURWAYS = {
    'red':    ((255, 0, 0),     (170, 0, 0)),
    'blue':   ((0, 85, 170),    (0, 0, 170)),
    'white':  ((255, 255, 255), (170, 170, 170)),
    'green':  ((0, 170, 0),     (0, 85, 0)),
    'tan':    ((255, 170, 85),  (170, 85, 0)),
    'grey':   ((170, 170, 170), (85, 85, 85)),
    'black':  ((85, 85, 85),    (0, 0, 0)),
    'teal':   ((85, 170, 170),  (0, 85, 85)),
    'maroon': ((170, 0, 0),     (85, 0, 0)),
    'cream':  ((255, 255, 170), (170, 170, 85)),
}

CIVILIAN = ('red', 'blue', 'white', 'green', 'tan', 'grey', 'black', 'teal')

# ------------------------------------------------------- civilian bodies ----

SEDAN = (
    "............HHHHHHHHHH............",
    "..........ACCCCCCACCCCA...........",
    ".........ACWCCCCCACCCCCCA.........",
    "........ACWCCCCCCACCCCCCCCA.......",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAAAaAAAAAAAAAAAAAAA.",
    "LLAAAAKKKAAAAAAAAaASSAAAAKKKAAAArr",
    "AAAAAKKKKKAAAAAAAaAAAAAAKKKKKAAAAA",
    "SSAAKKGGGKKAAAAAAaAAAAAKKGGGKKAASS",
    ".aaaKKGWGKKaaaaaaaaaaaaKKGWGKKaaa.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
)

# Longer roof, squared tail — reads as a wagon rather than a saloon.
WAGON = (
    "...........HgggggggggggggggggggH..",
    ".........ACCCCCCACCCCCCCACCCCCCA..",
    "........ACWCCCCCACCCCCCCACCCCCCA..",
    ".......ACWCCCCCCACCCCCCCACCCCCCCA.",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAAaAAAAAAAAAAAAAAAA.",
    "LLAAAAKKKAAAAAAAaASSAAAAAKKKAAAArr",
    "AAAAAKKKKKAAAAAAaAAAAAAAKKKKKAAAAA",
    "SSAAKKGGGKKAAAAAaAAAAAAKKGGGKKAASS",
    ".aaaKKGWGKKaaaaaaaaaaaaKKGWGKKaaa.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
)

HATCHBACK = (
    "..........HHHHHHHHHHHH......",
    "........ACCCCCCACCCCCCA.....",
    ".......ACWCCCCCACCCCCCCA....",
    "......ACWCCCCCCACCCCCCCCCA..",
    "..HHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAaAAAAAAAAAAA.",
    "LLAAAKKKAAAAAAAaASSAKKKAAArr",
    "AAAAKKKKKAAAAAAaAAAKKKKKAAAA",
    "SSAKKGGGKKAAAAAaAAKKGGGKKASS",
    ".aaKKGWGKKaaaaaaaaKKGWGKKaa.",
    "..gKKGGGKKggggggggKKGGGKKg..",
    "....KKKKK..........KKKKK....",
    ".....KKK............KKK.....",
)

PICKUP = (
    "....................................",
    "........HHHHHHHHH...................",
    ".......CWCCCACCCCA..................",
    ".......WCCCCACCCCA..................",
    "......CCCCCCACCCCA..................",
    ".....CACCCCCACCCCA..................",
    ".HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "AAAAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAA",
    "LLAAAAKKKAAAaASSAAaaaaaaaaaKKKaaaarr",
    "AAAAAKKKKKAAaAAAAAaaaaaaaaKKKKKaaaAA",
    "AAAAKKGGGKKAaAAAAAaaaaaaaKKGGGKKaaAA",
    "SSSAKKGWGKKAaAAAAAAAAAAAAKKGWGKKASSS",
    ".aaaKKGGGKKaaaaaaaaaaaaaaKKGGGKKaaa.",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
)

# Same cab, loaded bed — the farm version of the pickup.
PICKUP_LOAD = (
    "........................TTTTT.......",
    "........HHHHHHHHH....TTTTTTOTTTT....",
    ".......CWCCCACCCCA...TTTTOTTTTOT....",
    ".......WCCCCACCCCA.TTTTOTTTTTTTTTT..",
    "......CCCCCCACCCCA.TTOTTTTTTTOTTTT..",
    ".....CACCCCCACCCCA.TTTTTTTTTTTTTOT..",
    ".HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "AAAAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAA",
    "LLAAAAKKKAAAaASSAAaaaaaaaaaKKKaaaarr",
    "AAAAAKKKKKAAaAAAAAaaaaaaaaKKKKKaaaAA",
    "AAAAKKGGGKKAaAAAAAaaaaaaaKKGGGKKaaAA",
    "SSSAKKGWGKKAaAAAAAAAAAAAAKKGWGKKASSS",
    ".aaaKKGGGKKaaaaaaaaaaaaaaKKGGGKKaaa.",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
)

VAN = (
    ".....HHHHHHHHHHHHHHHHHHHHHHHHHHHH.",
    "....AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "....ACWCCCAaAAAAAAAAAAAAAAAAAAAAAA",
    "...AAWCCCCAaAAAAAAAAAAAAAAAAAAAAAA",
    "...ACCCCCCAaAAGGGGGGGGGGGGGGGGGAAA",
    "...CCCCCCCAaAAGWWWWWWWWWWWWWWWGAAA",
    "..ACCCCCCCAaAAGGGGGGGGGGGGGGGGGAAA",
    "..AAAAAAAAAaAAGWWWWWWWWWWWGGGGGAAA",
    "AAAAAAAAAAAaAAGGGGGGGGGGGGGGGGGAAA",
    "LLAAAAAAAAAaAAGGGGGGGGGGGGGGGGGArr",
    "AAAAAAKKKAAaAAAAAAAAAAAAAKKKAAAAAA",
    "AAAAAKKKKKAaAAAAAAAAAAAAKKKKKAAAAA",
    "AAAAKKGGGKKaAAAAAAAAAAAKKGGGKKAAAA",
    "SSAAKKGWGKKAAAAAAAAAAAAKKGWGKKAAAA",
    ".aaaKKGGGKKaaaaaaaaaaaaKKGGGKKaaaa",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
)

BOX_TRUCK = (
    "...........HHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...AAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...AAAAAAAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    "...ACWCCCAAaAAAaAAAAAAAAAAAAAAAAAAAaAAAa",
    "...CWCCCCAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    "..CCCCCCCAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    ".ACCCCCCCAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    ".AAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "LLAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "AAAAAKKKAAAaAAAAAAAAAAAAAAAAAAAKKKAAAAAa",
    "AAAAKKKKKAAaAAAAAAAAAAAAAAAAAAKKKKKAAAAa",
    "SSSKKGGGKKgggggggggggggggggggKKGGGKKggrr",
    "...KKGWGKKgggggggggggggggggggKKGWGKKggg.",
    "...KKGGGKK...................KKGGGKK....",
    "....KKKKK.....................KKKKK.....",
    ".....KKK.......................KKK......",
)

CAMPER = (
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH.",
    ".AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAACWCCCCCAAaaaaAACWCCCCCCCAAAA",
    "AAAAAAAAAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    "...CWCCCAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    "...CCCCCAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    ".AACCCCCAAAAAAAAAAAAAaaaaAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAaaaaAAAAAAAAAAAAAAA",
    "TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "LLAAAAAAAAAAAAAAAAAAAaaaaOOOOOOOOOOOOOOO",
    "AAAAAAKKKAAAAAAAAAAAAaaaaAAAAAKKKAAAAArr",
    "AAAAAKKKKKAAAAAAAAAAAaaaaAAAAKKKKKAAAAAA",
    "SSAAKKGGGKKAAAAAAAAAAAAAAAAAKKGGGKKAAAAA",
    ".aaaKKGWGKKaaaaaaaaaaaaaaaaaKKGWGKKaaaa.",
    "....KKGGGKK.................KKGGGKK.....",
    ".....KKKKK...................KKKKK......",
    "......KKK.....................KKK.......",
)

# ---------------------------------------------------- service, fixed art ----

SCHOOL_BUS = (
    "..WWROWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWORWW.",
    ".YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    ".YCWCCYYWCCCYWCCCYWCCCYWCCCYWCCCYWCCCYWCCCYY",
    ".YWCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "YOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "LLYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYrr",
    "YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "YYYYYYKKKKKYYYYYYYYYYYYYYYYYYYYYYKKKKKYYYYYY",
    "ggYYYKKGGGKKYYYYYYYYYYYYYYYYYYYYKKGGGKKYYYgg",
    ".ggggKKGWGKKggggggggggggggggggggKKGWGKKgggg.",
    ".....KKGGGKK....................KKGGGKK.....",
    "......KKKKK......................KKKKK......",
    ".......KKK........................KKK.......",
)

SHORT_BUS = (
    "......WWROWWWWWWWWWWWWWWWWWORWW.",
    ".....YYYYYYYYYYYYYYYYYYYYYYYYYYY",
    ".....YCWCCYYWCCCYWCCCYWCCCYWCCCY",
    ".....YWCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYYYYYYYYYYYYYYYYYYYYY",
    "YYYYYOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "LLYYYYYYYYYYYYYYYYYYYYYYYYYYYYrr",
    "YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "YYYYKKKKKYYYYYYYYYYYYYKKKKKYYYYY",
    "ggYKKGGGKKYYYYYYYYYYYKKGGGKKYYgg",
    ".ggKKGWGKKgggggggggggKKGWGKKggg.",
    "...KKGGGKK...........KKGGGKK....",
    "....KKKKK.............KKKKK.....",
    ".....KKK...............KKK......",
)

POLICE_CAR = (
    "..............RRR.BBB.............",
    "..............RRRgBBB.............",
    "............WWWWWWWWWW............",
    "..........WCCCCCCWCCCCW...........",
    ".........WCWCCCCCWCCCCCCW.........",
    "........WCWCCCCCCWCCCCCCCCW.......",
    "..WWWWWWWWWWWWWWWWWWWWWWWWWWWWWW..",
    ".WWWWWWWWbbbbbbbbKbbbbbbWWWWWWWWW.",
    "LLWWWWKKKbbbWWWbbKbSSbbbWKKKWWWWrr",
    "WWWWWKKKKKbbbbbbbKbbbbbbKKKKKWWWWW",
    "SSWWKKGGGKKbbbbbbKbbbbbKKGGGKKWWSS",
    ".GGGKKGWGKKGGGGGGGGGGGGKKGWGKKGGG.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
)

SHERIFF_SUV = (
    ".............RRR.BBB..............",
    ".............RRRgBBB..............",
    ".........WWWWWWWWWWWWWWWWWWWWWWW..",
    ".......WCWCCCCCWCWCCCCCWCWCCCCCCWW",
    ".......CCCCCCCCWCCCCCCCWCCCCCCCCWW",
    "......CCCCCCCCCWCCCCCCCWCCCCCCCCWW",
    ".....CCCCCCCCCCWCCCCCCCWCCCCCCCCWW",
    ".WWWWWWWWWWWWWWGWWWWWWWGWWWWWWWWWW",
    "WWWWWWWWWWWWWWWGWWWWWWWGWWWWWWWWWW",
    "LLnnnnnnnnYYYnnGnnnnnnnGnnnnnnnnrr",
    "nnnnnnKKKnYYYnnGnnnnnnnGnKKKnnnnnn",
    "WWWWWKKKKKWWWWWGWWWWWWWGKKKKKWWWWW",
    "WWWWKKGGGKKWWWWGWWWWWWWKKGGGKKWWWW",
    "SSWWKKGWGKKWWWWWWWWWWWWKKGWGKKWWSS",
    ".GGGKKGGGKKGGGGGGGGGGGGKKGGGKKGGG.",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
)

FIRE_PUMPER = (
    ".....RRRBBB...............................",
    ".....RRRBBB...............................",
    "...RRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSSS.",
    "...RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...RCWCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...CWCCCCCCRRRRRSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "..CCCCCCCCCRRRRRSggggggSggggggSgggggggSRRR",
    ".RCCCCCCCCCRRRRRSgGgGggSgGgGggSggGgGggSRRR",
    ".RRRRRRRRRRRRRRRSggggggSggggggSgggggggSRRR",
    "RRRRRRRRRRRRRRRRSggggggSggggggSgggggggSRrr",
    "LLRRRRRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "RRRRRRKKKRRRRRRRRRRRRRRRKKKRRRRRRKKKRRRRRR",
    "RWWWWKKKKKWWWWWWWWWWWWWKKKKKWWWWKKKKKWWWWW",
    "SSSRKKGGGKKRRRRRRRRRRRKKGGGKKRRKKGGGKKRRRR",
    "...GKKGWGKKGGGGGGGGGGGKKGWGKKGGKKGWGKKGGG.",
    "....KKGGGKK...........KKGGGKK..KKGGGKK....",
    ".....KKKKK.............KKKKK....KKKKK.....",
    "......KKK...............KKK......KKK......",
)

FIRE_LADDER = (
    ".SSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "..S...S...S...S...S...S...S...S...S...S...S.",
    ".SSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "......RRRBBB........ggggg...................",
    "...RRRRRRRRRRR......ggggg...................",
    "...RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...RCWCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...CWCCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "..CCCCCCCCCRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSRRR",
    ".RCCCCCCCCCRRRRRSgggggggSgggggggSgggggggSRRR",
    ".RRRRRRRRRRRRRRRSgggggggSgggggggSgggggggSRrr",
    "LLRRRRRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "RRRRRRKKKRRRRRRRRRRRRRRRRRKKKRRRRRRKKKRRRRRR",
    "RWWWWKKKKKWWWWWWWWWWWWWWWKKKKKWWWWKKKKKWWWWW",
    "SSSRKKGGGKKRRRRRRRRRRRRRKKGGGKKRRKKGGGKKRRRR",
    "...GKKGWGKKGGGGGGGGGGGGGKKGWGKKGGKKGWGKKGGG.",
    "....KKGGGKK.............KKGGGKK..KKGGGKK....",
    ".....KKKKK...............KKKKK....KKKKK.....",
    "......KKK.................KKK......KKK......",
)

AMBULANCE = (
    "..............RRR.BBB................",
    "..............RRRgBBB................",
    "............WWWWWWWWWWWWWWWWWWWWWWWWW",
    "............GWWWWWWWWWWRRRWWWWWWWWWWW",
    "...WWWWWWWWWGWWWWWWWWWWRRRWWWWCWCCCWW",
    "...WWWWWWWWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "...WCWCCCCWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "...CWCCCCCWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "..CCCCCCCCWWGWWWWWWWWWWRRRWWWWWWWWWWW",
    ".WCCCCCCCCWWGWWWWWWWWWWRRRWWWWWWWWWWW",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "LLWWWWKKKWWWGWWWWWWWWWWWWWWKKKWWWWWrr",
    "WWWWWKKKKKWWGWWWWWWWWWWWWWKKKKKWWWWWW",
    "SSSWKKGGGKKWWWWWWWWWWWWWWKKGGGKKWWWWW",
    ".GGGKKGWGKKGGGGGGGGGGGGGGKKGWGKKGGGG.",
    "....KKGGGKK..............KKGGGKK.....",
    ".....KKKKK................KKKKK......",
    "......KKK..................KKK.......",
)

MAIL_TRUCK = (
    "....WWWWWWWWWWWWWWWWWWWWWWWWW.",
    "...WWWWWWWWWWWWWWWWWWWWWWWWWWW",
    "...WCWCCCCWGWWWWWWWWWWWWWWWWWW",
    "...WWCCCCCWGWWWbbbbbbWWWWWWWWW",
    "...CCCCCCCWGWWWbWWWbbbbWWWWWWW",
    "..CCCCCCCCWGWWWbbbbbbWWWWWWWWW",
    "..CCCCCCCCWGWWWbbbbbbWWWWWWWWW",
    ".WWWWWWWWWWGWWWWWWWWWWWWWWWWWW",
    "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "LLWWWKKKWWWGWWWWWWWWWWKKKWWWWW",
    "WWWWKKKKKWWGWWWWWWWWWKKKKKWWrr",
    "WWWKKGGGKKWGWWWWWWWWKKGGGKKWWW",
    "SSWKKGWGKKWWWWWWWWWWKKGWGKKWWW",
    ".GGKKGGGKKGGGGGGGGGGKKGGGKKGG.",
    "....KKKKK............KKKKK....",
    ".....KKK..............KKK.....",
)

TOW_BOOM = (
    "................................SS....",
    "..............................SSgg....",
    "......OOO...................SSS.gg....",
    "...TTTTTTTTTTTT...........SSS...gg....",
    "...TTTTTTTTTTTT.........SSS.....gg....",
    "...TCWCCCCCCTTT.......SSS.......gg....",
    "...CWCCCCCCCTTT.....SSS........KK.....",
    "..CCCCCCCCCCTTT...SSS..........K......",
    ".TCCCCCCCCCCTTT.gggg..................",
    ".TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "LLTTTTTTTTTTTTTTOOOOOOOOOOOOOOOOOOOOrr",
    "TTTTTTKKKTTTTTTTOOOOOOOOOOOOOKKKOOOOTT",
    "TTTTTKKKKKTTTTTTTTTTTTTTTTTTKKKKKTTTTT",
    "SSSTKKGGGKKTTTTTTTTTTTTTTTTKKGGGKKTTTT",
    ".gggKKGWGKKggggggggggggggggKKGWGKKgggg",
    "....KKGGGKK................KKGGGKK....",
    ".....KKKKK..................KKKKK.....",
    "......KKK....................KKK......",
)

TOW_FLATBED = (
    "......OOO.................................",
    "...TTTTTTTTTTT............................",
    "...TTTTTTTTTTT............................",
    "...TCWCCCCCTTT............................",
    "...CWCCCCCCTTT............................",
    "..CCCCCCCCCTTTg...........................",
    ".TCCCCCCCCCTTTg...........................",
    ".TTTTTTTTTTTTTgggg........................",
    "LLTTTTTTTTTTTTgSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "TTTTTTKKKTTTTTSSSSSSSSSSSSKKKSSSSSSKKKSSSS",
    "TTTTTKKKKKTTTTgggggggggggKKKKKggggKKKKKgrr",
    "SSSTKKGGGKKTTTggggggggggKKGGGKKggKKGGGKKgg",
    ".gggKKGWGKKgggggggggggggKKGWGKKggKKGWGKKgg",
    "....KKGGGKK.............KKGGGKK..KKGGGKK..",
    ".....KKKKK...............KKKKK....KKKKK...",
    "......KKK.................KKK......KKK....",
)

DUMP_TRUCK = (
    ".................TTTOTTTTTOTTTT.......",
    "..........GGGGGGGGGGGGGGGGGGGGGGGGG...",
    "............GGGGGGGGGGGGGGGGGGGGGGGGGG",
    "...OOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...OOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...OCWCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...CWCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "..CCCCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    ".OCCCCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    ".OOOOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "LLOOOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "OOOOOKKKOOOOO..gggggggggKKKgggggKKKgg.",
    "OOOOKKKKKOOOOOOOOOOOOOOKKKKKOOOKKKKKrr",
    "SSSKKGGGKKOOOOOOOOOOOOKKGGGKKOKKGGGKKO",
    ".ggKKGWGKKggggggggggggKKGWGKKgKKGWGKK.",
    "...KKGGGKK............KKGGGKK.KKGGGKK.",
    "....KKKKK..............KKKKK...KKKKK..",
    ".....KKK................KKK.....KKK...",
)

TRACTOR = (
    "...............HHHHHHHHHHHH...",
    ".......gg.....AAAAAAAAAAAAAA..",
    "........g.......ACWCCCCCCA....",
    "........g.......AWCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "...HHHHHHHHHHHHHA...KKKKKA....",
    "..AAAAAAAAAAAAAAAAKKKKKKKKKA..",
    "..LLaaaaaaaaAAAAAKKKKKKKKKKK..",
    "..AAaaaaaaaaAAAAAKKKYYYYYKKK..",
    "..AKKKKKAAAAAAAAKKKYYYYYYYKKK.",
    "..KKKKKKKaaaaaaaKKKYYYKYYYKKK.",
    "..KKYYYKKaaaaaaaKKKYYYYYYYKKK.",
    "..KKYKYKK........KKKYYYYYKKK..",
    "..KKYYYKK........KKKKKKKKKKK..",
    "..KKKKKKK.........KKKKKKKKK...",
    "...KKKKK............KKKKK.....",
)

# Blue stripe, not red: with a red stripe this was indistinguishable from the
# ambulance at a glance, and they are the two most similar shapes in the set.
ICE_CREAM = (
    ".......................WW...........",
    ".....................WWWW...........",
    ".....................RRRR...........",
    "............GWWWWWWWWWTTWWWWWWWWWWWW",
    "...WWWWWWWWWGWWWWWWWWWWWWWWWWWWWWWWW",
    "...WWWWWWWWWGWWWRRWWRRWWRRWWRRWWRRWW",
    "...WCWCCCCWWGWWWRWWWRWWWRWWWRWWWRWWW",
    "...CWCCCCCWWGWWWCCCCCCCCCCCCCCCCCCWW",
    "..CCCCCCCCWWGWWWCCOCCCRCCCNCCCCCCCWW",
    ".WCCCCCCCCWWGWWWCCTCCCTCCCTCCCCCCCWW",
    ".WWWWWWWWWWWGWWWCCCCCCCCCCCCCCCCCCWW",
    "LLWWWWWWWWWWGWWSSSSSSSSSSSSSSSSSSSSW",
    "WWWWWWKKKWWWGWWWWWWWWWWWWWWKKKWWWWrr",
    "BBBBBKKKKKBBBBBBBBBBBBBBBBKKKKKBBBBB",
    "BBBBKKGGGKKBBBBBBBBBBBBBBKKGGGKKBBBB",
    ".GGGKKGWGKKGGGGGGGGGGGGGGKKGWGKKGGG.",
    "....KKGGGKK..............KKGGGKK....",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
)

SNOW_PLOUGH = (
    "......................TTTTTTTTTTTTTTTT......",
    "...................TTTTTTTTTTTTTTTTTTTTTTT..",
    "..........YYY....ggggggggggggggggggggggggggg",
    ".......OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    ".......OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "S......OCWCCCCCOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SW.....CWCCCCCCOOOOOYYKKYYKKYYKKYYKKYYKKYYOO",
    "SSG...CCCCCCCCCOOOOOYYKKYYKKYYKKYYKKYYKKYYOO",
    "SSG..OCCCCCCCCCOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SSG..OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SSG.LLOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOrr",
    "SSG.OOOOOOKKKOOOOOOOOOOOOOOOOOOOOOOKKKOOOOOO",
    "SSGggOOOOKKKKKOOOOOOOOOOOOOOOOOOOOKKKKKOOOOO",
    "SSGggSSOKKGGGKKOOOOOOOOOOOOOOOOOOKKGGGKKOOOO",
    "SSG..gggKKGWGKKggggggggggggggggggKKGWGKKggg.",
    "SSG.....KKGGGKK..................KKGGGKK....",
    "SSG......KKKKK....................KKKKK.....",
    "SSG.......KKK......................KKK......",
)

# Floats are recoloured too, but from a themed set rather than the civilian
# one — a parade float's whole job is to be the colour of the occasion.
PARADE_FLOAT = (
    ".....................KK.....................",
    "......RR..YY.........KKK...........BB..RR...",
    ".....RRRRYYYY......KKKKK..........BBBBRRRR..",
    ".....RRRRYYYY.......TTT...........BBBBRRRR..",
    "......RR..YY........RRRR...........BB..RR...",
    "......S...S.......TRRRRT...........S...S....",
    "......S...S.HHHHHHHHHHHHHHHHHHHH...S...S....",
    "......S...S.AAAAAAAAAAAAAAAAAAAA...S...S....",
    "...AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA...",
    "...AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA...",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR.",
    ".RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR.",
    ".WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW.",
    ".WWWWWWKKKKKWWWWWWWWWWWWWWWWWWWWKKKKKWWWWWW.",
    ".BBBBBKKKKKKKBBBBBBBBBBBBBBBBBBKKKKKKKBBBBB.",
    ".BBBBBKKGWGKKBBBBBBBBBBBBBBBBBBKKGWGKKBBBBB.",
    ".ggaagKKKKKKKggaaggaaggaaggaaggKKKKKKKgaagg.",
    ".......KKKKK....................KKKKK.......",
)


# name, sprite, weight, when, colourways, parks-at-the-kerb
#
# `park` is a separate question from the weights: a fire engine and a
# school bus drive past, they do not sit outside the bakery all afternoon.
# The parked slots draw only from vehicles flagged True.
#
# Rarity tiers follow the Pixel City fly-by scheme, already tuned there:
# 240 common / 80 uncommon / 12 rare / 1 practically never. The spread has to
# be this wide to mean anything, because something crosses every couple of
# hours — a narrow set puts the rarity on screen every few days.
#
# 'when' gates a vehicle to a condition rather than weighting it down:
#   any      always eligible
#   day      daylight only — a school bus at 2am is jarring, not rare
#   winter   only when the season is winter
#   holiday  daylight, and only during a holiday window
ROSTER = [
    ("Sedan",           SEDAN,        240, "any",     CIVILIAN,  True),
    ("Pickup",          PICKUP,       200, "any",     CIVILIAN,  True),
    ("Hatchback",       HATCHBACK,    180, "any",     CIVILIAN,  True),
    ("Wagon",           WAGON,        160, "any",     CIVILIAN,  True),
    ("Panel van",       VAN,          140, "day",     ('white', 'tan', 'blue', 'grey'), True),
    ("Loaded pickup",   PICKUP_LOAD,  100, "day",     ('red', 'blue', 'green', 'tan'), True),
    ("Mail truck",      MAIL_TRUCK,   100, "day",     None,      True),
    ("School bus",      SCHOOL_BUS,    90, "day",     None,      False),
    ("Box truck",       BOX_TRUCK,     80, "day",     ('white', 'tan', 'teal'), True),
    ("Police cruiser",  POLICE_CAR,    70, "any",     None,      True),
    ("Tractor",         TRACTOR,       60, "day",     ('green', 'red'), True),
    ("Sheriff SUV",     SHERIFF_SUV,   40, "any",     None,      True),
    ("Short bus",       SHORT_BUS,     36, "day",     None,      False),
    ("Camper",          CAMPER,        30, "day",     ('white', 'cream', 'tan'), True),
    ("Ambulance",       AMBULANCE,     24, "any",     None,      False),
    ("Tow truck (boom)", TOW_BOOM,     20, "any",     None,      False),
    ("Dump truck",      DUMP_TRUCK,    18, "day",     None,      False),
    ("Tow (flatbed)",   TOW_FLATBED,   16, "any",     None,      True),
    ("Fire pumper",     FIRE_PUMPER,   14, "any",     None,      False),
    ("Fire ladder",     FIRE_LADDER,   10, "any",     None,      False),
    ("Ice cream truck", ICE_CREAM,     12, "day",     None,      False),
    ("Snow plough",     SNOW_PLOUGH,  120, "winter",  None,      False),
    ("Parade float",    PARADE_FLOAT, 200, "holiday", ('green', 'red', 'blue'), False),
]


# Biggest a vehicle may be. The parked slots in main.c (CAR_X) are spaced for
# MAX_W, and MAX_H keeps the tallest truck under the top of a shop door.
MAX_W, MAX_H = 44, 19


def size(sprite):
    return max(len(r) for r in sprite), len(sprite)


def variants(entry):
    """Every (label, colourway) this roster entry can appear as."""
    name, sprite, weight, when, ways, _park = entry
    if not ways:
        return [(name, None)]
    return [("%s — %s" % (name, w), w) for w in ways]


def draw(cv, sprite, x0, y0, way=None):
    """Blit a sprite with its BOTTOM-LEFT at (x0, y0) — vehicles sit on a road,
    so the baseline is the useful anchor, not the top.

    `way` names a COLOURWAYS entry; 'A'/'a' resolve through it. A sprite with
    no A/a is unaffected, so passing a colourway to a fixed-art vehicle is
    harmless rather than an error.
    """
    body, shadow = COLOURWAYS.get(way, (None, None))
    w, h = size(sprite)
    for j, row in enumerate(sprite):
        for i, ch in enumerate(row):
            if ch == '.':
                continue
            if ch == 'A':
                c = body or COLOURS['W']
            elif ch == 'H':
                c = tuple(255 if v >= 170 else v + 85
                          for v in (body or COLOURS['W']))
            elif ch == 'a':
                c = shadow or COLOURS['g']
            else:
                c = COLOURS.get(ch)
            if c:
                cv.put(x0 + i, y0 - h + 1 + j, c)


def total_variants():
    return sum(len(variants(e)) for e in ROSTER)


def check_roster():
    """A colourway on a sprite with no A/a slots is a lie: the label promises a
    colour the art cannot show. The snow plough shipped that way in the first
    variant pass — labelled 'grey', rendered orange — so this is asserted
    rather than left to the eye, which read it as correct."""
    problems = []
    for name, sprite, _w, _when, ways, _park in ROSTER:
        slots = any('A' in r or 'a' in r for r in sprite)
        if ways and not slots:
            problems.append("%s lists colourways but has no A/a slots" % name)
        if slots and not ways:
            problems.append("%s has A/a slots but no colourways" % name)
        if max(len(r) for r in sprite) > MAX_W:
            problems.append("%s is wider than %dpx" % (name, MAX_W))
        if len(sprite) > MAX_H:
            problems.append("%s is taller than %d rows — it would stand taller "
                            "than a shop door" % (name, MAX_H))
    return problems
