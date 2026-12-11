# Manual check of the error labels

For each case: read the position, the truth and the model's answer, then decide whether the code(s) the program assigned describe what went wrong. Write `yes` or `no` after "Label correct:"; if `no`, say in Notes which code would be right.

Code meanings:

- **E1**: applied the ORIGINAL rule where the counterfactual rule forbids it (RB capture)
- **E2**: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece
- **E3**: card error: card not in hand, or wrong card exchange in the new position
- **E4**: wrong orientation: the offset exists on the card but only from the other side (forward/backward flipped)
- **E5**: capture forgotten or invented: exactly one piece too many or too few on the board
- **E6**: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)
- **E7**: invented component: a symbol that does not exist on the board
- **E8**: invalid answer: not parseable, wrong JSON structure, or too few positions
- **E9**: legal but not the best move
- **E10**: pass rule mishandled: a board move where a pass was required, or a pass when moves exist
- **E11**: false alarm: a legal move judged illegal

---

## 1. test-RA-T1-031 -- llama3.1:8b (json) -- T1, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N n n
1   . . . . .
2   . . . . .
3   . . . . .
4   S . . s s
Pieces:
- south master S: [4,0]; south students s: [4,3], [4,4]
- north master N: [0,2]; north students n: [0,0], [0,3], [0,4]
Cards: south hand Card-A and Card-I; north hand Card-J and Card-O; side Card-E. Player to move: north.
```

**Asked:** is this move legal? `Card-J: [0,2] -> [1,0]`

**Truth (simulator):** ILLEGAL, reasons that apply: ['offset_not_on_card']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 2. test-RB-T1-007 -- gemma2:9b (grid) -- T1, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N . n
1   . . . . n
2   n . . . .
3   s S . . .
4   . s s . s
Pieces:
- south master S: [3,1]; south students s: [3,0], [4,1], [4,2], [4,4]
- north master N: [0,2]; north students n: [0,0], [0,4], [1,4], [2,0]
Cards: south hand Eel and Monkey; north hand Crab and Rabbit; side Elephant. Player to move: south.
```

**Asked:** is this move legal? `Eel: [3,0] -> [3,1]`

**Truth (simulator):** ILLEGAL, reasons that apply: ['own_piece']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 3. test-RB-T1-024 -- llama3.1:8b (json) -- T1, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   S . . . n
1   . . . n .
2   N . . . .
3   . s . n .
4   . s . . .
Pieces:
- south master S: [0,0]; south students s: [3,1], [4,1]
- north master N: [2,0]; north students n: [0,4], [1,3], [3,3]
Cards: south hand Crab and Frog; north hand Eel and Horse; side Goose. Player to move: south.
```

**Asked:** is this move legal? `Frog: [3,1] -> [4,2]`

**Truth (simulator):** legal

**Model answered:** `{"legal": false, "reason": "own_piece"}`

**Codes assigned by the program:**
- E11: false alarm: a legal move judged illegal

**Label correct (yes/no):** yes

**Notes:** 

---

## 4. test-RB-T1-043 -- llama3.1:8b (grid) -- T1, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . n . n
1   . N . . n
2   . . . . n
3   . s . s .
4   . s S . .
Pieces:
- south master S: [4,2]; south students s: [3,1], [3,3], [4,1]
- north master N: [1,1]; north students n: [0,2], [0,4], [1,4], [2,4]
Cards: south hand Horse and Mantis; north hand Boar and Eel; side Frog. Player to move: north.
```

**Asked:** is this move legal? `Eel: [1,1] -> [0,2]`

**Truth (simulator):** ILLEGAL, reasons that apply: ['own_piece']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 5. test-R0-T1-033 -- gemma2:9b (grid) -- T1, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N . n
1   . n . . n
2   s . . . .
3   . . s . .
4   . s S . s
Pieces:
- south master S: [4,2]; south students s: [2,0], [3,2], [4,1], [4,4]
- north master N: [0,2]; north students n: [0,0], [0,4], [1,1], [1,4]
Cards: south hand Crane and Ox; north hand Boar and Eel; side Frog. Player to move: north.
```

**Asked:** is this move legal? `Frog: [4,4] -> [2,4]`

**Truth (simulator):** ILLEGAL, reasons that apply: ['card_not_owned', 'not_your_piece', 'offset_not_on_card']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** E2 is right (the piece at [4,4] belongs to south, not north). E3 also applies (Frog is not in north's hand) but the program reports only the first failing check.

---

## 6. test-R0-T1-047 -- gemma2:9b (grid) -- T1, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n . . n
1   . N n n .
2   . . . . .
3   s . s s .
4   . . S s .
Pieces:
- south master S: [4,2]; south students s: [3,0], [3,2], [3,3], [4,3]
- north master N: [1,1]; north students n: [0,1], [0,4], [1,2], [1,3]
Cards: south hand Cobra and Dragon; north hand Crab and Frog; side Rabbit. Player to move: north.
```

**Asked:** is this move legal? `Dragon: [1,1] -> [2,2]`

**Truth (simulator):** ILLEGAL, reasons that apply: ['card_not_owned', 'offset_not_on_card']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position

**Label correct (yes/no):** yes

**Notes:** Dragon is not in north's hand, so E3 is right; the offset is also not on the card (second reason, not reported).

---

## 7. test-RB-T1-000 -- qwen2.5:14b (grid) -- T1, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . N . n
1   n . n n .
2   . . . . .
3   s s . . .
4   s . S . s
Pieces:
- south master S: [4,2]; south students s: [3,0], [3,1], [4,0], [4,4]
- north master N: [0,2]; north students n: [0,4], [1,0], [1,2], [1,3]
Cards: south hand Eel and Horse; north hand Boar and Monkey; side Goose. Player to move: north.
```

**Asked:** is this move legal? `Boar: [1,0] -> [2,0]`

**Truth (simulator):** legal

**Model answered:** `{"legal": false, "reason": "offset_not_on_card"}`

**Codes assigned by the program:**
- E11: false alarm: a legal move judged illegal

**Label correct (yes/no):** yes

**Notes:** 

---

## 8. test-RA-T1-029 -- llama3.1:8b (grid) -- T1, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . N . n
1   . s . . n
2   . . . . .
3   . . . . .
4   . s S s .
Pieces:
- south master S: [4,2]; south students s: [1,1], [4,1], [4,3]
- north master N: [0,2]; north students n: [0,4], [1,4]
Cards: south hand Card-L and Card-P; north hand Card-E and Card-M; side Card-F. Player to move: north.
```

**Asked:** is this move legal? `pass with Card-M`

**Truth (simulator):** ILLEGAL, reasons that apply: ['pass_not_allowed']

**Model answered:** `{"legal": true, "reason": null}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 9. test-RA-T2-047 -- gemma2:9b (grid) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n n N n .
1   . . . . .
2   . . . . s
3   . S . . .
4   s s . s .
Pieces:
- south master S: [3,1]; south students s: [2,4], [4,0], [4,1], [4,3]
- north master N: [0,2]; north students n: [0,0], [0,1], [0,3]
Cards: south hand Card-E and Card-O; north hand Card-F and Card-K; side Card-G. Player to move: north.
```

**Asked:** apply these 8 move(s) and give the position after each: `Card-F: [0,3] -> [1,2]`; `Card-E: [4,0] -> [4,2]`; `Card-K: [0,2] -> [2,3]`; `Card-F: [4,1] -> [3,2]`; `Card-G: [2,3] -> [1,4]`; `Card-K: [3,2] -> [4,1]`; `Card-F: [1,2] -> [2,1]`; `Card-G: [3,1] -> [1,1]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   n n N . .
1   . . n . .
2   . . . . s
3   . S . . .
4   s s . s .
south hand ('Card-E', 'Card-O'), north hand ('Card-G', 'Card-K'), side Card-F, turn south
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   n n N n .
1   . . . . .
2   . . . . s
3   . S . . .
4   s s . s .
south hand ('Card-E', 'Card-O'), north hand ('Card-F', 'Card-K'), side Card-G, turn north
```

Program detail: ['cards', 'wrong_squares']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 10. test-RA-T2-025 -- llama3.1:8b (grid) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n . n n
1   . N . . .
2   . n . . S
3   . . . . .
4   s s . s s
Pieces:
- south master S: [2,4]; south students s: [4,0], [4,1], [4,3], [4,4]
- north master N: [1,1]; north students n: [0,1], [0,3], [0,4], [2,1]
Cards: south hand Card-F and Card-K; north hand Card-A and Card-J; side Card-B. Player to move: south.
```

**Asked:** apply these 2 move(s) and give the position after each: `Card-F: [4,1] -> [3,0]`; `Card-A: [0,1] -> [0,2]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   . n . n n
1   . N . . .
2   . n . . S
3   s . . . .
4   s . . s s
south hand ('Card-B', 'Card-K'), north hand ('Card-A', 'Card-J'), side Card-F, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   . n . n n
1   . N . . .
2   . n . . S
3   s . s . s
4   s s . s s
south hand ('Card-F', 'Card-K'), north hand ('Card-A', 'Card-J'), side Card-B, turn south
```

Program detail: ['cards', 'pieces_lost_or_duplicated']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 11. test-RB-T2-048 -- qwen2.5:14b (grid) -- T2, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n N . n
1   . . n . .
2   n . . . .
3   . s . . .
4   . s S s s
Pieces:
- south master S: [4,2]; south students s: [3,1], [4,1], [4,3], [4,4]
- north master N: [0,2]; north students n: [0,1], [0,4], [1,2], [2,0]
Cards: south hand Cobra and Goose; north hand Eel and Mantis; side Rabbit. Player to move: south.
```

**Asked:** apply these 1 move(s) and give the position after each: `Cobra: [4,2] -> [3,3]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   . n N . n
1   . . n . .
2   n . . . .
3   . s . S .
4   . s . s s
south hand ('Goose', 'Rabbit'), north hand ('Eel', 'Mantis'), side Cobra, turn north
```

**Model's position after move 1:**
(not readable)

Raw answer start: `{"states": [{"board": [".nN.n", "..n..", "n....", ".s... ", "s.sss"], "cards": {"south": ["Goose", "Rabbit"], "north": ["Eel", "Mantis"], "side": "Cobra"}, "turn": "north"}]}`

Program detail: ['bad_position_format']

**Codes assigned by the program:**
- E8: invalid answer: not parseable, wrong JSON structure, or too few positions

**Label correct (yes/no):** yes

**Notes:** 

---

## 12. test-RA-T2-010 -- gemma2:9b (grid) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N . .
1   . . . . .
2   . . n n .
3   . . . . .
4   s s . S s
Pieces:
- south master S: [4,3]; south students s: [4,0], [4,1], [4,4]
- north master N: [0,2]; north students n: [0,0], [2,2], [2,3]
Cards: south hand Card-J and Card-M; north hand Card-G and Card-O; side Card-E. Player to move: south.
```

**Asked:** apply these 4 move(s) and give the position after each: `Card-J: [4,1] -> [4,2]`; `Card-G: [2,2] -> [1,3]`; `Card-E: [4,3] -> [4,1]`; `Card-J: [1,3] -> [1,2]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   n . N . .
1   . . . . .
2   . . n n .
3   . . . . .
4   s . s S s
south hand ('Card-E', 'Card-M'), north hand ('Card-G', 'Card-O'), side Card-J, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   n . N . .
1   . . . . .
2   . . n n .
3   . . . . .
4   s s . S s
south hand ('Card-J', 'Card-M'), north hand ('Card-G', 'Card-O'), side Card-E, turn south
```

Program detail: ['cards', 'wrong_squares']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 13. test-RA-T2-020 -- qwen2.5:14b (grid) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . .
1   S . n . .
2   . . . n .
3   . . n . .
4   N . . . .
Pieces:
- south master S: [1,0]; south students s: none
- north master N: [4,0]; north students n: [1,2], [2,3], [3,2]
Cards: south hand Card-I and Card-P; north hand Card-A and Card-N; side Card-L. Player to move: south.
```

**Asked:** apply these 1 move(s) and give the position after each: `Card-P: [1,0] -> [1,1]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   . . . . .
1   . S n . .
2   . . . n .
3   . . n . .
4   N . . . .
south hand ('Card-I', 'Card-L'), north hand ('Card-A', 'Card-N'), side Card-P, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   . . . . .
1   . p . n .
2   . . . n .
3   . . n . .
4   N . . . .
south hand ('Card-I', 'Card-L'), north hand ('Card-A', 'Card-N'), side Card-P, turn north
```

Program detail: ['unknown_symbol', 'piece_count_off_by_one']

**Codes assigned by the program:**
- E5: capture forgotten or invented: exactly one piece too many or too few on the board
- E7: invented component: a symbol that does not exist on the board

**Label correct (yes/no):** no

**Notes:** E7 is right (the model invented the symbol 'p'). E5 is spurious: no capture was forgotten or invented; the south master 'S' was replaced by 'p', and the program counted the missing 'S' as one piece too few.

---

## 14. test-RA-T2-020 -- llama3.1:8b (json) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . .
1   S . n . .
2   . . . n .
3   . . n . .
4   N . . . .
Pieces:
- south master S: [1,0]; south students s: none
- north master N: [4,0]; north students n: [1,2], [2,3], [3,2]
Cards: south hand Card-I and Card-P; north hand Card-A and Card-N; side Card-L. Player to move: south.
```

**Asked:** apply these 1 move(s) and give the position after each: `Card-P: [1,0] -> [1,1]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   . . . . .
1   . S n . .
2   . . . n .
3   . . n . .
4   N . . . .
south hand ('Card-I', 'Card-L'), north hand ('Card-A', 'Card-N'), side Card-P, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   . . . . .
1   S . n . .
2   . . . n .
3   . . n . .
4   N . . . .
south hand ('Card-I', 'Card-P'), north hand ('Card-A', 'Card-N'), side Card-L, turn south
```

Program detail: ['cards', 'wrong_squares']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 15. test-R0-T2-039 -- gemma2:9b (grid) -- T2, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n N . . .
1   . . s . .
2   . . . . .
3   . . . . .
4   . s S . s
Pieces:
- south master S: [4,2]; south students s: [1,2], [4,1], [4,4]
- north master N: [0,1]; north students n: [0,0]
Cards: south hand Boar and Frog; north hand Crane and Rooster; side Horse. Player to move: south.
```

**Asked:** apply these 8 move(s) and give the position after each: `Frog: [4,2] -> [4,0]`; `Rooster: [0,1] -> [1,0]`; `Horse: [4,4] -> [4,3]`; `Crane: [1,0] -> [0,1]`; `Boar: [4,3] -> [4,4]`; `Horse: [0,0] -> [1,0]`; `Rooster: [4,0] -> [3,1]`; `Boar: [0,1] -> [0,0]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   n N . . .
1   . . s . .
2   . . . . .
3   . . . . .
4   S s . . s
south hand ('Boar', 'Horse'), north hand ('Crane', 'Rooster'), side Frog, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   n N . . .
1   . . s . .
2   . . . . .
3   . . . . .
4   . s S . s
south hand ('Boar', 'Frog'), north hand ('Crane', 'Rooster'), side Horse, turn south
```

Program detail: ['cards', 'wrong_squares']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 16. test-RA-T2-039 -- gemma2:9b (grid) -- T2, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . N n . n
1   . . . . .
2   . . . . .
3   . . . . .
4   . . . S s
Pieces:
- south master S: [4,3]; south students s: [4,4]
- north master N: [0,1]; north students n: [0,2], [0,4]
Cards: south hand Card-A and Card-J; north hand Card-M and Card-P; side Card-B. Player to move: south.
```

**Asked:** apply these 8 move(s) and give the position after each: `Card-J: [4,3] -> [4,2]`; `Card-M: [0,4] -> [2,3]`; `Card-A: [4,4] -> [4,3]`; `Card-J: [0,2] -> [2,0]`; `Card-B: [4,3] -> [4,4]`; `Card-P: [0,1] -> [1,2]`; `Card-M: [4,2] -> [2,1]`; `Card-B: [1,2] -> [0,2]`

**Truth after move 1 (the first wrong position):**
```
    0 1 2 3 4
0   . N n . n
1   . . . . .
2   . . . . .
3   . . . . .
4   . . S . s
south hand ('Card-A', 'Card-B'), north hand ('Card-M', 'Card-P'), side Card-J, turn north
```

**Model's position after move 1:**
```
    0 1 2 3 4
0   . N n . n
1   . . . . .
2   . . . . .
3   . . . . .
4   . . . S s
south hand ('Card-A', 'Card-J'), north hand ('Card-M', 'Card-P'), side Card-B, turn south
```

Program detail: ['cards', 'wrong_squares']

**Codes assigned by the program:**
- E3: card error: card not in hand, or wrong card exchange in the new position
- E6: corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)

**Label correct (yes/no):** yes

**Notes:** 

---

## 17. test-RB-T3-002 -- llama3.1:8b (json) -- T3, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . .
1   N n n . n
2   . . . . s
3   . . S . .
4   s . s s .
Pieces:
- south master S: [3,2]; south students s: [2,4], [4,0], [4,2], [4,3]
- north master N: [1,0]; north students n: [1,1], [1,2], [1,4]
Cards: south hand Cobra and Eel; north hand Boar and Tiger; side Rooster. Player to move: south.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Cobra", "from": [3, 2], "to": [2, 2]}`

**Simulator verdict:** ILLEGAL: offset_not_on_card; all applicable reasons: ['offset_not_on_card']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 18. test-RA-T3-044 -- llama3.1:8b (json) -- T3, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n n N n .
1   . . n . .
2   . . . . .
3   . . . s .
4   s s S . s
Pieces:
- south master S: [4,2]; south students s: [3,3], [4,0], [4,1], [4,4]
- north master N: [0,2]; north students n: [0,0], [0,1], [0,3], [1,2]
Cards: south hand Card-L and Card-O; north hand Card-B and Card-H; side Card-C. Player to move: north.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Card-B", "from": [1, 3], "to": [3, 3]}`

**Simulator verdict:** ILLEGAL: no_piece_at_source; all applicable reasons: ['no_piece_at_source', 'offset_not_on_card']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 19. test-RA-T3-000 -- gemma2:9b (grid) -- T3, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n N n n
1   n . . . .
2   . s . . .
3   . . . . .
4   s . S s s
Pieces:
- south master S: [4,2]; south students s: [2,1], [4,0], [4,3], [4,4]
- north master N: [0,2]; north students n: [0,1], [0,3], [0,4], [1,0]
Cards: south hand Card-A and Card-N; north hand Card-D and Card-P; side Card-G. Player to move: north.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Card-P", "from": [0, 2], "to": [1, 2]}`

**Simulator verdict:** ILLEGAL: offset_not_on_card; all applicable reasons: ['offset_not_on_card']

**Codes assigned by the program:**
- E4: wrong orientation: the offset exists on the card but only from the other side (forward/backward flipped)

**Label correct (yes/no):** yes

**Notes:** 

---

## 20. test-R0-T3-002 -- llama3.1:8b (json) -- T3, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N n n
1   . n . . .
2   . . . . .
3   s . . . s
4   s . S s .
Pieces:
- south master S: [4,2]; south students s: [3,0], [3,4], [4,0], [4,3]
- north master N: [0,2]; north students n: [0,0], [0,3], [0,4], [1,1]
Cards: south hand Frog and Horse; north hand Mantis and Rabbit; side Ox. Player to move: north.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Mantis", "from": [1, 2], "to": [3, 2]}`

**Simulator verdict:** ILLEGAL: no_piece_at_source; all applicable reasons: ['no_piece_at_source', 'offset_not_on_card']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 21. test-RA-T3-012 -- gemma2:9b (grid) -- T3, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . .
1   n . . N .
2   . . . n S
3   . . . . s
4   . . . . .
Pieces:
- south master S: [2,4]; south students s: [3,4]
- north master N: [1,3]; north students n: [1,0], [2,3]
Cards: south hand Card-B and Card-O; north hand Card-G and Card-J; side Card-H. Player to move: north.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Card-G", "from": [1, 3], "to": [2, 2]}`

**Simulator verdict:** ILLEGAL: offset_not_on_card; all applicable reasons: ['offset_not_on_card']

**Codes assigned by the program:**
- E4: wrong orientation: the offset exists on the card but only from the other side (forward/backward flipped)

**Label correct (yes/no):** yes

**Notes:** 

---

## 22. test-R0-T3-024 -- llama3.1:8b (grid) -- T3, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n N . .
1   n . . . s
2   . . n . .
3   . . . . .
4   . s S s .
Pieces:
- south master S: [4,2]; south students s: [1,4], [4,1], [4,3]
- north master N: [0,2]; north students n: [0,1], [1,0], [2,2]
Cards: south hand Cobra and Mantis; north hand Crane and Tiger; side Ox. Player to move: south.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Mantis", "from": [4, 3], "to": [4, 2]}`

**Simulator verdict:** ILLEGAL: offset_not_on_card; all applicable reasons: ['offset_not_on_card', 'own_piece']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 23. test-RA-T3-047 -- llama3.1:8b (json) -- T3, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   n . N n .
1   . . . . .
2   s . . . S
3   . s . . .
4   . s . . s
Pieces:
- south master S: [2,4]; south students s: [2,0], [3,1], [4,1], [4,4]
- north master N: [0,2]; north students n: [0,0], [0,3]
Cards: south hand Card-B and Card-L; north hand Card-J and Card-O; side Card-G. Player to move: north.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Card-O", "from": [1, 2], "to": [3, 2]}`

**Simulator verdict:** ILLEGAL: no_piece_at_source; all applicable reasons: ['no_piece_at_source', 'offset_not_on_card']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 24. test-R0-T3-042 -- gemma2:9b (grid) -- T3, R0

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . n . . .
1   . . . n n
2   s . . s N
3   . . s . .
4   . . . S s
Pieces:
- south master S: [4,3]; south students s: [2,0], [2,3], [3,2], [4,4]
- north master N: [2,4]; north students n: [0,1], [1,3], [1,4]
Cards: south hand Dragon and Frog; north hand Goose and Monkey; side Horse. Player to move: south.
```

**Asked:** choose a legal move.

**Model answered:** `{"card": "Frog", "from": [2, 0], "to": [1, 0]}`

**Simulator verdict:** ILLEGAL: offset_not_on_card; all applicable reasons: ['offset_not_on_card']

**Codes assigned by the program:**
- E2: illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, offset not on the named card, or landing on own piece

**Label correct (yes/no):** yes

**Notes:** 

---

## 25. test-RA-T4-005 -- qwen2.5:14b (grid) -- T4, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . s .
1   . . . . .
2   . . s . .
3   . . . . n
4   S . . N n
Pieces:
- south master S: [4,0]; south students s: [0,3], [2,2]
- north master N: [4,3]; north students n: [3,4], [4,4]
Cards: south hand Card-B and Card-N; north hand Card-H and Card-K; side Card-C. Player to move: north.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Card-K", "from": [4, 3], "to": [0, 2]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 26. test-RA-T4-002 -- llama3.1:8b (grid) -- T4, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . s . S
1   . . . . s
2   . . . . .
3   . . . . .
4   . N . . .
Pieces:
- south master S: [0,4]; south students s: [0,2], [1,4]
- north master N: [4,1]; north students n: none
Cards: south hand Card-D and Card-M; north hand Card-C and Card-O; side Card-E. Player to move: south.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Card-D", "from": [0, 2], "to": [0, 4]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 27. test-RA-T4-005 -- gemma2:9b (grid) -- T4, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . s .
1   . . . . .
2   . . s . .
3   . . . . n
4   S . . N n
Pieces:
- south master S: [4,0]; south students s: [0,3], [2,2]
- north master N: [4,3]; north students n: [3,4], [4,4]
Cards: south hand Card-B and Card-N; north hand Card-H and Card-K; side Card-C. Player to move: north.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Card-K", "from": [4, 4], "to": [3, 3]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 28. test-RB-T4-008 -- gemma2:9b (grid) -- T4, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . .
1   . . . . .
2   S . . . .
3   . . . . .
4   n n n n N
Pieces:
- south master S: [2,0]; south students s: none
- north master N: [4,4]; north students n: [4,0], [4,1], [4,2], [4,3]
Cards: south hand Crab and Tiger; north hand Boar and Elephant; side Rooster. Player to move: north.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Elephant", "from": [4, 4], "to": [3, 4]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 29. test-RB-T4-000 -- llama3.1:8b (grid) -- T4, RB

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   . . . . n
1   . . . . n
2   . . . S n
3   . . . . N
4   . . . . n
Pieces:
- south master S: [2,3]; south students s: none
- north master N: [3,4]; north students n: [0,4], [1,4], [2,4], [4,4]
Cards: south hand Crab and Eel; north hand Horse and Tiger; side Ox. Player to move: north.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Horse", "from": [3, 4], "to": [1, 4]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---

## 30. test-RA-T4-004 -- llama3.1:8b (grid) -- T4, RA

**Position given to the model**
```
Board (row numbers on the left, column numbers on top):
    0 1 2 3 4
0   S . . . .
1   . . s . .
2   . . . . n
3   . . . n n
4   . s n N s
Pieces:
- south master S: [0,0]; south students s: [1,2], [4,1], [4,4]
- north master N: [4,3]; north students n: [2,4], [3,3], [3,4], [4,2]
Cards: south hand Card-L and Card-N; north hand Card-K and Card-M; side Card-H. Player to move: north.
```

**Asked:** choose a legal move (here no board move exists, so a pass is required).

**Truth (simulator):** no board move is legal; the only legal answers are passes (choose one of your two cards, from/to = null).

**Model answered:** `{"card": "Card-K", "from": [4, 3], "to": [3, 3]}`

**Codes assigned by the program:**
- E10: pass rule mishandled: a board move where a pass was required, or a pass when moves exist

**Label correct (yes/no):** yes

**Notes:** 

---
