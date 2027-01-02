script "SearchPastedLine"
/*
Copyright (C) 2026 OXT-Beyond contributors.

This file is part of OXT-Beyond, a fork of LiveCode Community.

LiveCode is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License v3 as published by the Free
Software Foundation.

LiveCode is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or
FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License
for more details.

You should have received a copy of the GNU General Public License
along with LiveCode.  If not see <http://www.gnu.org/licenses/>.  */

-- OXT-Beyond: the boxes "Find" and "Replace with" of Find and Replace show
-- one line. Text that was pasted with the line break after it left the caret
-- on the empty line below, and the box looked empty: it was pasted again and
-- again, and Replace All put all of it into the script (richmond62 on the
-- forum, 31 December 2026). The caret goes to the end of the words now, and
-- the text stays as it was pasted.

local sStack, sClipboard

on TestSetup
   put revIDEPaletteToStackName("search") into sStack
   put the clipboardData["text"] into sClipboard
   if there is a stack sStack then close stack sStack
   revIDEOpenPalette "search"
   wait 300 milliseconds with messages
   enable field "Replace" of card 1 of stack sStack
end TestSetup

on TestTeardown
   set the clipboardData["text"] to sClipboard
   if sStack is not empty and there is a stack sStack then close stack sStack
end TestTeardown

-- pBefore is in the box pName with the caret at its end when pText is pasted.
-- Returns how many characters of the box are before the caret.
private function __CaretAfterPaste pName, pBefore, pText
   local tField
   put the long id of field pName of card 1 of stack sStack into tField
   focus on nothing
   set the text of tField to pBefore
   focus on tField
   select after text of tField
   set the clipboardData["text"] to pText
   paste
   wait 50 milliseconds with messages
   TestAssert pName & ": the text is as it was pasted, of" && the number of chars of pText && "characters", \
         the text of tField is pBefore & pText
   return word 4 of the selectedChunk
end __CaretAfterPaste

on TestAPastedLineIsSeen
   local tName
   repeat for each item tName in "Search Term,Replace"
      TestAssert tName & ": one line", __CaretAfterPaste(tName, empty, "addLetter 1" & return) is 11
      TestAssert tName & ": two line breaks", __CaretAfterPaste(tName, empty, "addLetter 1" & return & return) is 11
      TestAssert tName & ": after other words", __CaretAfterPaste(tName, "x ", "addLetter 1" & return) is 13
      TestAssert tName & ": the last of two lines", __CaretAfterPaste(tName, empty, "one" & return & "two" & return) is 7
      TestAssert tName & ": again, before the first one's line break", __CaretAfterPaste(tName, empty, "one" & return) is 3
      paste
      wait 50 milliseconds with messages
      TestAssert tName & ": both are seen", word 4 of the selectedChunk is 6 and the text of field tName of card 1 of stack sStack is "oneone" & return & return
   end repeat
end TestAPastedLineIsSeen

on TestOtherPastesAreAsTheyWere
   local tName
   repeat for each item tName in "Search Term,Replace"
      TestAssert tName & ": no line break", __CaretAfterPaste(tName, empty, "addLetter 1") is 11
      TestAssert tName & ": two lines", __CaretAfterPaste(tName, empty, "one" & return & "two") is 7
      TestAssert tName & ": line breaks alone", __CaretAfterPaste(tName, empty, return & return) is 2
   end repeat
end TestOtherPastesAreAsTheyWere

-- Return begins a new line in "Replace with", and the caret stays there. (What
-- the engine does with the key is done here: the tests' window may not have
-- the keyboard.)
on TestATypedLineBreakIsKept
   local tField
   put the long id of field "Replace" of card 1 of stack sStack into tField
   focus on nothing
   set the text of tField to "one"
   focus on tField
   set the text of tField to "one" & return
   select after text of tField
   dispatch "textChanged" to tField
   TestAssert "a new line", the text of tField is "one" & return
   TestAssert "the caret is in it", word 4 of the selectedChunk is 4
end TestATypedLineBreakIsKept
