script "ScriptEditorDialogs"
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

-- OXT-Beyond: the Script Editor's dialogs and two of its menus. Words were
-- cut off in "Save changes" and in the one about scripts that were changed
-- outside; New Watch was called "New Breakpoint", and its labels were in
-- two fonts; Step Out showed the key of Step Into; and the menu of a
-- breakpoint in the gutter had the letters of the code.

constant kStack = "TestScriptEditorDialogs"
constant kNoticed = "revSEUnappliedDialog,revSEModifiedExternallyDialog,revSEEditBreakpoint"

local sRects

on TestSetup
   local tMain, tDialog
   put revScriptEditorMain() into tMain
   lock messages
   create stack kStack
   set the behavior of stack kStack to the long id of stack "revseutilities"
   set the behavior of stack "revSEEditBreakpoint" to \
         the long id of stack revIDEScriptEditorBehavior("edit breakpoint")
   unlock messages
   set the defaultStack to kStack
   repeat for each item tDialog in kNoticed
      put the rect of stack tDialog into sRects[tDialog]
   end repeat
end TestSetup

on TestTeardown
   local tDialog
   lock messages
   repeat for each item tDialog in kNoticed
      close stack tDialog
      set the visible of stack tDialog to true
      set the textFont of stack tDialog to empty
      set the textSize of stack tDialog to empty
      set the rect of stack tDialog to sRects[tDialog]
   end repeat
   unlock messages
   if there is a stack kStack then
      revIDESetUnedited kStack
      lock messages
      delete stack kStack
      unlock messages
   end if
end TestTeardown

-- What stands in for a Script Editor: how many lines its script has
private command __Caller
   set the script of stack kStack to "on revSEGetLineCount" & return & "   return 12345" & return & \
         "end revSEGetLineCount" & return & "on revSEGetSelectedHandler" & return & \
         "   return empty" & return & "end revSEGetSelectedHandler"
   set the cCaller of stack "revSEEditBreakpoint" to the long id of stack kStack
   set the cObject of stack "revSEEditBreakpoint" to the long id of stack kStack
end __Caller

-- The words of pDialog that do not have the room they need, in its fonts.
-- (The words of a window that is not open have no size. A field's formatted
-- size has a margin of eight points on each side, and nothing is cut while
-- one of the two is still there.)
private function __Cut pDialog
   local tCut, tField, i
   repeat with i = 1 to the number of fields of card 1 of stack pDialog
      put the long id of field i of card 1 of stack pDialog into tField
      if text of tField is empty or the style of tField is not "transparent" then next repeat
      if the formattedWidth of tField is 0 then put the short name of tField && "is not measured" & return after tCut
      if the dontWrap of tField and the formattedWidth of tField - 8 > the width of tField then
         put the short name of tField && "is" && the width of tField && "wide, not" && the formattedWidth of tField - 8 & return after tCut
      end if
      if the formattedHeight of tField - 8 > the height of tField then
         put the short name of tField && "is" && the height of tField && "high, not" && the formattedHeight of tField - 8 & return after tCut
      end if
   end repeat
   return tCut
end __Cut

-- The desktop's own font, and Ubuntu's, one of the widest
on TestTheWordsOfTheDialogsHaveRoom
   local tDialog, tFont, tCut
   __Caller
   set the cMode of stack "revSEEditBreakpoint" to "new"
   set the cType of stack "revSEEditBreakpoint" to "breakpoint"
   repeat for each item tDialog in kNoticed
      lock messages
      set the visible of stack tDialog to false
      open stack tDialog
      unlock messages
      repeat for each item tFont in "the desktop's,DejaVu Sans"
         if tFont is "DejaVu Sans" then
            if tFont is not among the lines of the fontNames then next repeat
            set the textFont of stack tDialog to tFont
            set the textSize of stack tDialog to 13
         end if
         if tDialog is "revSEEditBreakpoint" then dispatch "update" to stack tDialog
         put __Cut(tDialog) into tCut
         TestDiagnostic tDialog & "," && tFont & ":" && the effective textFont of stack tDialog && the effective textSize of stack tDialog && tCut
         TestAssert "the words of" && tDialog && "have room," && tFont && "font", tCut is empty
      end repeat
   end repeat
end TestTheWordsOfTheDialogsHaveRoom

-- What is in the window about changes from outside, from top to bottom:
-- the words, the list, the buttons, and the window's edge
on TestTheRowsOfTheModifiedDialog
   local tCard
   put the long id of card 1 of stack "revSEModifiedExternallyDialog" into tCard
   TestAssert "the list is below the words", the top of field "Field" of tCard >= the bottom of field "Label Field" of tCard
   TestAssert "the buttons are below the list", the top of button "Reload" of tCard >= the bottom of field "Field" of tCard and \
         the top of button "Cancel" of tCard is the top of button "Reload" of tCard
   TestAssert "the buttons are in the window", \
         the bottom of button "Reload" of tCard < the height of stack "revSEModifiedExternallyDialog"
end TestTheRowsOfTheModifiedDialog

on TestTheBreakpointDialogSaysWhatItIsFor
   local tMode, tType, tWant
   __Caller
   repeat for each item tMode in "new,edit"
      repeat for each item tType in "breakpoint,watch"
         set the cMode of stack "revSEEditBreakpoint" to tMode
         set the cType of stack "revSEEditBreakpoint" to tType
         dispatch "update" to stack "revSEEditBreakpoint"
         put "New" into tWant
         if tMode is "edit" then put "Edit" into tWant
         put space & "Breakpoint" after tWant
         if tType is "watch" then put "Watch" into word 2 of tWant
         set the caseSensitive to true
         TestAssert "its name is" && tWant, the title of stack "revSEEditBreakpoint" is tWant
      end repeat
   end repeat
end TestTheBreakpointDialogSaysWhatItIsFor

-- Its labels are in one font, each in line with what it is for, and both
-- of its halves are as wide
on TestTheBreakpointDialogLinesUp
   local tCard, tLabel, tPair, tGroup
   put the long id of card 1 of stack "revSEEditBreakpoint" into tCard
   repeat for each item tLabel in "1012,1025,1027,1030,1031"
      TestAssert "label" && tLabel && "is in the window's font", \
            the textFont of field id tLabel of tCard is empty and the textSize of field id tLabel of tCard is empty and \
            the textStyle of field id tLabel of tCard is among the items of ",plain"
   end repeat
   repeat for each line tPair in "1012,1014" & return & "1025,1018" & return & "1030,1029"
      TestAssert "field" && item 2 of tPair && "is in line with its label", \
            the top of field id (item 2 of tPair) of tCard - the top of field id (item 1 of tPair) of tCard is 1 and \
            the left of field id (item 2 of tPair) of tCard > the right of field id (item 1 of tPair) of tCard
   end repeat
   -- (the frame of the first is one point thinner when it is a plain one)
   TestAssert "a condition's field ends where the other one does", \
         abs((the right of field "Condition" of group "Watch" of tCard - the left of group "Watch" of tCard) - \
         (the right of field "Condition" of group "Breakpoint" of tCard - the left of group "Breakpoint" of tCard)) <= 2
end TestTheBreakpointDialogLinesUp

-- The editor's menubar on the system pPlatform, with a menu for the
-- debugger while a script is stopped, or not
private function __DebugMenu pPlatform, pStopped
   local tScript, tContext
   set the defaultStack to kStack
   if there is not a button "Menubar behavior" of card 1 of stack kStack then
      create button "Menubar behavior"
      copy group "Menubar" of card "Main" of stack "revSETemplate" to card 1 of stack kStack
      set the behavior of group "Menubar" of card 1 of stack kStack to \
            the long id of button "Menubar behavior" of card 1 of stack kStack
   end if
   put the script of stack revIDEScriptEditorBehavior("menubar") into tScript
   replace "private command" with "command" in tScript
   replace "seGetPlatform()" with quote & pPlatform & quote in tScript
   set the script of button "Menubar behavior" of card 1 of stack kStack to tScript
   if pStopped then put "debug" into tContext["mode"]
   dispatch "buildDebugMenu" to group "Menubar" of card 1 of stack kStack with tContext
   return the text of button "Debug" of group "Menubar" of card 1 of stack kStack
end __DebugMenu

-- A menu shows no Shift for F11, so the key of Step Out is among its words.
-- What the script gets when it is chosen is after the bar, as it was
on TestStepOutHasItsOwnKey
   local tPlatform, tStopped, tMenu, tInto, tOut
   repeat for each item tPlatform in "Win32,Linux,MacOS"
      repeat for each item tStopped in "true,false"
         put __DebugMenu(tPlatform, tStopped) into tMenu
         put line lineOffset("Step Into", tMenu) of tMenu into tInto
         put line lineOffset("Step Out", tMenu) of tMenu into tOut
         TestDiagnostic tPlatform & "," && tStopped & ":" && tInto & "," && tOut
         if tPlatform is "MacOS" then
            TestAssert "macOS: two keys", tInto ends with "/I" and tOut ends with "/T"
         else
            TestAssert "Step Into is F11:" && tPlatform, tInto ends with "/F11"
            TestAssert "Step Out is Shift+F11:" && tPlatform, tOut contains "Step Out (Shift+F11)/|" and tOut ends with "|Step Out"
         end if
      end repeat
   end repeat
end TestStepOutHasItsOwnKey

-- The right-click menu of a breakpoint has the letters of the window, not
-- those of the code beside it
on TestTheMenuOfABreakpoint
   local tGutter, tMenu
   set the defaultStack to kStack
   copy group "Gutter" of card "Main" of stack "revSETemplate" to card 1 of stack kStack
   put the long id of group "Gutter" of card 1 of stack kStack into tGutter
   set the behavior of tGutter to the long id of stack revIDEScriptEditorBehavior("gutter")
   set the textFont of tGutter to "Courier"
   set the textSize of tGutter to 24
   dispatch "updateContextMenu" to tGutter with (3 & return & "active" & return & "true" & return & "3")
   put the long id of button "Breakpoint Context Menu" of tGutter into tMenu
   TestAssert "the menu is that of the line", line 1 of the text of tMenu is "(Breakpoint (line 3)"
   TestAssert "it has the window's font", the effective textFont of tMenu is the effective textFont of stack kStack and \
         the effective textFont of tMenu is not "Courier"
   TestAssert "and its size", the effective textSize of tMenu is the effective textSize of stack kStack
end TestTheMenuOfABreakpoint
