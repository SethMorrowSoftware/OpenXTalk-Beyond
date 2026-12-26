script "TestWindowWords"
/*
Copyright (C) 2026 OXT-Beyond contributors.

This file is part of OXT-Beyond.

OXT-Beyond is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License v3 as published by the Free
Software Foundation.

OXT-Beyond is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or
FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License
for more details.

You should have received a copy of the GNU General Public License
along with OXT-Beyond.  If not see <http://www.gnu.org/licenses/>.  */

-- OXT-Beyond: whether the words of a window of the IDE have the room they
-- need, for the tests of its windows.
--
--   put the long id of stack <this file> into sWords
--   insert the script of sWords into back
--   openUnseen "revRotate"
--   put wordsWithoutRoom("revRotate") into tCut  -- in the window's own font
--   setWindowFont "revRotate", "DejaVu Sans", 13
--   ...
--   closeUnseen "revRotate"
--   remove the script of sWords from back

local sFont, sSize, sVisible

-- The words of a window that is not open have no size, so it is opened,
-- without its messages and where nobody sees it
command openUnseen pStack
   lock messages
   keepWindowFont pStack
   put the visible of stack pStack into sVisible[pStack]
   set the visible of stack pStack to false
   open stack pStack
   unlock messages
end openUnseen

command closeUnseen pStack
   lock messages
   giveBackWindowFont pStack
   close stack pStack
   set the visible of stack pStack to sVisible[pStack]
   unlock messages
end closeUnseen

-- (a window that its own scripts have opened already is measured between
-- these two)
command keepWindowFont pStack
   put the textFont of stack pStack into sFont[pStack]
   put the textSize of stack pStack into sSize[pStack]
end keepWindowFont

command giveBackWindowFont pStack
   setWindowFont pStack, sFont[pStack], sSize[pStack]
end giveBackWindowFont

command setWindowFont pStack, pFont, pSize
   set the textFont of stack pStack to pFont
   set the textSize of stack pStack to pSize
end setWindowFont

-- The two fonts the tests measure in: the desktop's own, and Ubuntu's, one
-- of the widest. Each line is a font and a size
function fontsToMeasureIn pStack
   local tFonts
   put sFont[pStack] & tab & sSize[pStack] into tFonts
   if "DejaVu Sans" is among the lines of the fontNames then put return & "DejaVu Sans" & tab & 13 after tFonts
   return tFonts
end fontsToMeasureIn

-- One line for each label, check box, radio button and button of the card
-- pCard of stack pStack whose words do not have the room they need: which
-- it is, how wide or high it is and how wide or high it must be. The
-- formatted size has a margin on each side (8 points for a field, 4 for a
-- button), and nothing is cut off while one of the two is still there
function wordsWithoutRoom pStack, pCard
   local tCut, tControl, tCard, tKind, tMargin, tWraps, tHigh, i
   if pCard is empty then put 1 into pCard
   put the long id of card pCard of stack pStack into tCard
   repeat with i = 1 to the number of controls of tCard
      put the long id of control i of tCard into tControl
      if not isShown(tControl) then next repeat
      put word 1 of tControl into tKind
      if tKind is "field" then
         if the style of tControl is not "transparent" or the text of tControl is empty then next repeat
         put 8 into tMargin
         put not the dontWrap of tControl into tWraps
         put highWithoutEmptyLines(tControl) into tHigh
         if tHigh - tMargin > the height of tControl then
            put describeControl(tControl) && "is" && the height of tControl && "high, not" && tHigh - tMargin & return after tCut
         end if
      else if tKind is "button" then
         if not the showName of tControl or the style of tControl is "menu" and the menuMode of tControl is not "option" then next repeat
         if (the label of tControl is empty and the short name of tControl is empty) then next repeat
         put 4 into tMargin
         put false into tWraps
      else
         next repeat
      end if
      if the formattedWidth of tControl is 0 then
         put describeControl(tControl) && "is not measured" & return after tCut
      else if not tWraps and the formattedWidth of tControl - tMargin > the width of tControl then
         put describeControl(tControl) && "is" && the width of tControl && "wide, not" && the formattedWidth of tControl - tMargin & return after tCut
      end if
   end repeat
   return tCut
end wordsWithoutRoom

-- The buttons and menus of the card that are lower than a Mac's, which lose
-- their upper edge there
function buttonsTooLow pStack, pCard
   local tLow, tControl, tCard, i
   if pCard is empty then put 1 into pCard
   put the long id of card pCard of stack pStack into tCard
   repeat with i = 1 to the number of buttons of tCard
      put the long id of button i of tCard into tControl
      if not isShown(tControl) then next repeat
      if the style of tControl is "standard" and the height of tControl < 23 or \
            the style of tControl is "menu" and the menuMode of tControl is "option" and the height of tControl < 22 then
         put describeControl(tControl) && "is" && the height of tControl && "high" & return after tLow
      end if
   end repeat
   return tLow
end buttonsTooLow

-- The formatted height of a field, without the empty lines that some of the
-- IDE's labels end with
private function highWithoutEmptyLines pField
   local tHigh, tText
   put the formattedHeight of pField into tHigh
   put the text of pField into tText
   repeat while the last char of tText is return
      subtract the formattedHeight of line 1 of pField from tHigh
      delete the last char of tText
   end repeat
   return tHigh
end highWithoutEmptyLines

private function describeControl pControl
   local tWords
   put the short name of pControl into tWords
   if word 1 of pControl is "field" then put line 1 of the text of pControl into tWords
   if word 1 of pControl is "button" and the label of pControl is not empty then put line 1 of the label of pControl into tWords
   return word 1 to 3 of pControl && quote & tWords & quote
end describeControl

private function isShown pControl
   repeat while word 1 of pControl is not "card" and word 1 of pControl is not "stack"
      if not the visible of pControl then return false
      put the long id of the owner of pControl into pControl
   end repeat
   return true
end isShown
