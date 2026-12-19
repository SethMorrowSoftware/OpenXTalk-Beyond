script "IDEStyleTextOwnerColor"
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

-- OXT-Beyond: Text > Color > Use Owner's Color (ideStyleText) takes the
-- text colour off, and the Text menu's Yellow Hilite where the selected
-- text has it. OpenXTalk Lite (.91) emptied the backColor of whatever was
-- selected, so with an object selected it also took the object's own
-- background colour away, and with text selected any background colour the
-- text had; LiveCode Community changed only the text colour.

constant kStack = "TestStyleTextOwnerColorStack"

on TestSetup
   create invisible stack kStack
   set the defaultStack to kStack
   create button "Button"
   create field "Text"
   put "hello world again" into field "Text"
end TestSetup

on TestTeardown
   if there is a stack kStack then delete stack kStack
end TestTeardown

on TestAnObjectKeepsItsBackgroundColor
   set the backColor of button "Button" of stack kStack to "255,0,0"
   set the textColor of button "Button" of stack kStack to "0,0,255"
   ideStyleText empty, the long id of button "Button" of stack kStack, false, "color", "Use Owner's Color"
   TestAssert "the text colour is taken off", the textColor of button "Button" of stack kStack is empty
   TestAssert "the background colour stays", the backColor of button "Button" of stack kStack is "255,0,0"
end TestAnObjectKeepsItsBackgroundColor

on TestTheYellowHiliteIsTakenOff
   local tField
   put the long id of field "Text" of stack kStack into tField
   ideStyleText "char 1 to 5 of field 1", tField, true, "color", "Yellow Hilite"
   TestAssert "Yellow Hilite", the backColor of char 1 to 5 of field "Text" of stack kStack is "255,255,170"
   ideStyleText "char 1 to 5 of field 1", tField, true, "color", "Use Owner's Color"
   TestAssert "Use Owner's Color takes it off", the backColor of char 1 to 5 of field "Text" of stack kStack is empty
   TestAssert "and the text colour", the textColor of char 1 to 5 of field "Text" of stack kStack is empty
end TestTheYellowHiliteIsTakenOff

on TestTextKeepsAnotherBackgroundColor
   set the backColor of char 7 to 11 of field "Text" of stack kStack to "0,255,0"
   ideStyleText "char 7 to 11 of field 1", the long id of field "Text" of stack kStack, true, "color", "Use Owner's Color"
   TestAssert "a background colour that is not the hilite stays", \
         the backColor of char 7 to 11 of field "Text" of stack kStack is "0,255,0"
end TestTextKeepsAnotherBackgroundColor
