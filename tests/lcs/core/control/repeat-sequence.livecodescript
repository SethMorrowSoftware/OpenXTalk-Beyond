script "CoreControlRepeatSequence"
/*
Copyright (C) 2026 OXT-Beyond contributors.

This file is part of OXT-Beyond.

OXT-Beyond is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License v3 as published by the Free
Software Foundation.

OXT-Beyond is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License
for more details.

You should have received a copy of the GNU General Public License
along with OXT-Beyond.  If not see <http://www.gnu.org/licenses/>.  */

/*
"repeat for each key" and "repeat for each element" go through an array
whose keys are whole numbers with no gaps (a numeric sequence) in the
order of its keys (bug 15457, anomaly 16449). They now list the array once
in that order (MCArrayListNumericSequence) instead of looking each key up
by its number, and a key in native characters is read from its characters
(get_name_as_index in foundation-legacy.cpp). These tests hold the loops,
and "is a numeric sequence", to what they gave before: where a sequence
starts, the order it was filled in, keys that are not whole numbers
written the plain way, characters that are not native, and an array that
the loop itself changes. tests/lcs/core/control/repeat.livecodescript has
the first tests of the order.
*/

private function _KeysInLoopOrder pArray
   local tKeys
   repeat for each key tKey in pArray
      put tKey & comma after tKeys
   end repeat
   return tKeys
end _KeysInLoopOrder

private function _ElementsInLoopOrder pArray
   local tElements
   repeat for each element tElement in pArray
      put tElement & comma after tElements
   end repeat
   return tElements
end _ElementsInLoopOrder

private function _Sorted pList
   delete the last char of pList
   sort items of pList
   return pList
end _Sorted

on TestFromANegativeNumber
   local tArray, tKey, tElement
   repeat with i = -3 to 3
      put "v" & i into tArray[i]
   end repeat
   TestAssert "keys from -3", _KeysInLoopOrder(tArray) is "-3,-2,-1,0,1,2,3,"
   TestAssert "elements from -3", _ElementsInLoopOrder(tArray) is "v-3,v-2,v-1,v0,v1,v2,v3,"
   repeat for each key tKey in tArray
   end repeat
   TestAssert "the last key stays", tKey is 3
   repeat for each element tElement in tArray
   end repeat
   TestAssert "the last element stays", tElement is "v3"
end TestFromANegativeNumber

on TestFilledInAnyOrder
   local tArray
   repeat for each item tKey in "5,1,3,2,4,8,6,7"
      put tKey * 10 into tArray[tKey]
   end repeat
   TestAssert "keys in order", _KeysInLoopOrder(tArray) is "1,2,3,4,5,6,7,8,"
   TestAssert "elements in the order of their keys", \
         _ElementsInLoopOrder(tArray) is "10,20,30,40,50,60,70,80,"
   delete variable tArray[1]
   TestAssert "a sequence that now starts at 2", _KeysInLoopOrder(tArray) is "2,3,4,5,6,7,8,"
end TestFilledInAnyOrder

on TestOneElement
   local tArray
   put "only" into tArray[7]
   TestAssert "one key", _KeysInLoopOrder(tArray) is "7,"
   TestAssert "one element", _ElementsInLoopOrder(tArray) is "only,"
   TestAssert "is a numeric sequence", tArray is a numeric sequence
end TestOneElement

on TestNotASequence
   local tGap, tZero, tMinusZero, tPlus, tLong
   put "a" into tGap[1]
   put "b" into tGap[2]
   put "d" into tGap[4]
   TestAssert "a gap: every key", _Sorted(_KeysInLoopOrder(tGap)) is "1,2,4"
   TestAssert "a gap is not a numeric sequence", tGap is not a numeric sequence
   put "a" into tZero["01"]
   put "b" into tZero[2]
   TestAssert "a leading zero: every key", _Sorted(_KeysInLoopOrder(tZero)) is "01,2"
   TestAssert "a leading zero is not a numeric sequence", tZero is not a numeric sequence
   put "a" into tMinusZero["-0"]
   put "b" into tMinusZero[1]
   TestAssert "-0: every key", _Sorted(_KeysInLoopOrder(tMinusZero)) is "-0,1"
   TestAssert "-0 is not a numeric sequence", tMinusZero is not a numeric sequence
   put "a" into tPlus["+1"]
   put "b" into tPlus[2]
   TestAssert "+1 is not a numeric sequence", tPlus is not a numeric sequence
   put "a" into tLong["1234567890123456789"]
   TestAssert "a key past the largest index is not a numeric sequence", \
         tLong is not a numeric sequence
   put "a" into tLong["-"]
   TestAssert "a minus sign alone is not one either", tLong is not a numeric sequence
end TestNotASequence

on TestCharactersThatAreNotNative
   local tArabic, tAccent, tUnicodeDigits
   -- Arabic-Indic digit one: a digit, but not an index
   put "a" into tArabic[numToCodepoint(0x0661)]
   put "b" into tArabic[2]
   TestAssert "a digit that is not native is not an index", tArabic is not a numeric sequence
   TestAssert "every key", the number of lines of the keys of tArabic is 2
   -- A native character above 127 after a digit
   put "a" into tAccent["1" & numToCodepoint(233)]
   put "b" into tAccent[2]
   TestAssert "a native accent is not a digit", tAccent is not a numeric sequence
   -- Plain digits that came from UTF-16 text: still the index they spell
   put "x" into tUnicodeDigits[1]
   put "y" into tUnicodeDigits[textDecode(textEncode("2", "UTF-16"), "UTF-16")]
   put "z" into tUnicodeDigits[textDecode(textEncode("3", "UTF-8"), "UTF-8")]
   TestAssert "plain digits however they were made", tUnicodeDigits is a numeric sequence and \
         _KeysInLoopOrder(tUnicodeDigits) is "1,2,3,"
end TestCharactersThatAreNotNative

on TestTheLoopChangesTheArray
   local tArray, tSeen
   repeat with i = 1 to 5
      put i into tArray[i]
   end repeat
   repeat for each key tKey in tArray
      put tKey & ":" & tArray[tKey] & comma after tSeen
      delete variable tArray[tKey + 1]
      put "new" into tArray[tKey + 100]
   end repeat
   TestAssert "the loop goes through the array as it was", tSeen is "1:1,2:,3:,4:,5:,"
   TestAssert "and the changes are made", \
         the number of lines of the keys of tArray is 6 and tArray[1] is 1 and tArray[105] is "new"
   put empty into tSeen
   put empty into tArray
   repeat with i = 1 to 5
      put i into tArray[i]
   end repeat
   repeat for each element tElement in tArray
      put tElement & comma after tSeen
      put "changed" into tArray[tElement + 1]
   end repeat
   TestAssert "elements as they were", tSeen is "1,2,3,4,5,"
   TestAssert "and the array changed", tArray[2] is "changed" and tArray[6] is "changed"
end TestTheLoopChangesTheArray

on TestArraysAsElements
   local tArray, tNames
   repeat with i = 1 to 4
      put "n" & i into tArray[i]["name"]
   end repeat
   repeat for each element tElement in tArray
      put tElement["name"] & comma after tNames
   end repeat
   TestAssert "nested arrays as elements, in order", tNames is "n1,n2,n3,n4,"
end TestArraysAsElements

on TestALongSequence
   local tArray, tExpected, tKeys, tElements, tTotal
   repeat with i = -50000 to 49999
      put i into tArray[i]
   end repeat
   repeat for each key tKey in tArray
      if tKey is not tArray[tKey] then put "wrong:" & tKey & comma after tKeys
      add tKey to tTotal
   end repeat
   TestAssert "every key once", tKeys is empty and tTotal is -50000
   put empty into tKeys
   put -50001 into tExpected
   repeat for each key tKey in tArray
      if tKey is not tExpected + 1 then put tKey & comma after tKeys
      put tKey into tExpected
   end repeat
   TestAssert "keys from -50,000 to 49,999 in order", tKeys is empty and tExpected is 49999
   put -50001 into tExpected
   repeat for each element tElement in tArray
      if tElement is not tExpected + 1 then put tElement & comma after tElements
      put tElement into tExpected
   end repeat
   TestAssert "and their elements", tElements is empty and tExpected is 49999
end TestALongSequence
