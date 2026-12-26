script "PropertyInspectorAppearance"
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

-- OXT-Beyond: the Property Inspector in the light and the dark appearance.
-- Its editors take their colours and pictures when they are made: the tree
-- of the Custom properties was white in the dark one on Linux, and the
-- Geometry page showed a light window with dark menus in it. An Inspector
-- that is open when the desktop switches makes them again.

constant kStack = "TestInspectorAppearance"

on TestSetup
   create stack kStack
   set the rect of stack kStack to 60,60,360,260
   set the defaultStack to kStack
   create button "Push"
   set the rect of button "Push" to 140,20,240,50
   set the uOne of button "Push" to "first"
end TestSetup

on TestTeardown
   __CloseInspectors
   choose browse tool
   if kStack is among the lines of the mainStacks then
      revIDESetUnedited kStack
      delete stack kStack
   end if
end TestTeardown

private command __CloseInspectors
   local tStack
   repeat for each line tStack in the openStacks
      if tStack begins with "revPropertyPopup " then
         close stack tStack
      else if tStack begins with "revPropertyInspector" then
         set the cLocked of stack tStack to false
         close stack tStack
      end if
   end repeat
end __CloseInspectors

private function __ButtonID
   return the long id of button "Push" of card 1 of stack kStack
end __ButtonID

-- The Inspector open on the button at pSection, or empty
private function __Inspector pSection
   local tStack
   __CloseInspectors
   go stack kStack
   choose pointer tool
   revIDESelectObjects __ButtonID()
   wait 200 milliseconds with messages
   revIDEInspectObjects __ButtonID()
   wait 500 milliseconds with messages
   repeat for each line tStack in the openStacks
      if tStack begins with "revPropertyInspector" then
         dispatch "inspectorSectionChanged" to stack tStack with pSection
         wait 500 milliseconds with messages
         return tStack
      end if
   end repeat
   return empty
end __Inspector

-- The editor of pProperty in the Inspector pInspector, or empty
private function __Editor pInspector, pProperty
   local i, tName
   repeat with i = 1 to the number of groups of stack pInspector
      put empty into tName
      try
         put the editorProperty["property_name"] of group i of stack pInspector into tName
      end try
      if tName is pProperty then return the long id of group i of stack pInspector
   end repeat
   return empty
end __Editor

private function __Section pInspector
   dispatch function "inspectorSectionGetName" to stack pInspector
   return the result
end __Section

-- The desktop switches: what the IDE sends its windows then
private command __Switch
   ideMessageSend "ideSystemAppearanceChanged"
   wait 300 milliseconds with messages
end __Switch

on TestTheTreeIsMadeAgain
   local tInspector, tEditor, tTree, tRect, tValues
   put __Inspector("Custom") into tInspector
   TestAssert "the Inspector opens", tInspector is not empty
   if tInspector is empty then exit TestTheTreeIsMadeAgain
   put __Editor(tInspector, "customProperties") into tEditor
   TestAssert "at its custom properties", tEditor is not empty
   if tEditor is empty then exit TestTheTreeIsMadeAgain
   put the rect of stack tInspector into tRect
   -- (a colour of neither appearance)
   put the long id of widget 1 of tEditor into tTree
   set the backgroundColor of tTree to "1,2,3"
   __Switch
   put __Editor(tInspector, "customProperties") into tEditor
   TestAssert "the custom properties are there still", tEditor is not empty
   TestAssert "in the colours of the appearance", the backgroundColor of widget 1 of tEditor is not "1,2,3"
   put the arrayData of widget 1 of tEditor into tValues
   TestAssert "with their values", "uOne" is among the keys of tValues
   TestAssert "in the same section", __Section(tInspector) is "Custom"
   TestDiagnostic "the window was" && tRect && "and is" && the rect of stack tInspector
   TestAssert "the window is where it was", the rect of stack tInspector is tRect
end TestTheTreeIsMadeAgain

-- A name that is being typed is set, as when one clicks elsewhere
on TestWhatIsTypedCounts
   local tInspector, tEditor, tField, i
   put __Inspector("Basic") into tInspector
   if tInspector is empty then
      TestAssert "the Inspector opens", false
      exit TestWhatIsTypedCounts
   end if
   put __Editor(tInspector, "name") into tEditor
   repeat with i = 1 to the number of fields of tEditor
      if not the lockText of field i of tEditor then put the long id of field i of tEditor into tField
   end repeat
   TestAssert "the name has a field", tField is not empty
   if tField is empty then exit TestWhatIsTypedCounts
   set the defaultStack to tInspector
   select text of tField
   type "Pull"
   TestDiagnostic "typed" && text of tField & ", the focus is in" && the focusedObject
   __Switch
   TestAssert "what was typed is the button's name", there is a button "Pull" of card 1 of stack kStack
   TestAssert "and the Inspector shows it", the editorValue of __Editor(tInspector, "name") is "Pull"
end TestWhatIsTypedCounts

-- A popup that belongs to an editor stays open
on TestAnOpenPopupStays
   local tInspector, tEditor
   put __Inspector("Custom") into tInspector
   if tInspector is empty then
      TestAssert "the Inspector opens", false
      exit TestAnOpenPopupStays
   end if
   create stack "revPropertyPopup test"
   go stack "revPropertyPopup test"
   put __Editor(tInspector, "customProperties") into tEditor
   set the backgroundColor of widget 1 of tEditor to "1,2,3"
   __Switch
   TestAssert "the popup is open still", "revPropertyPopup test" is among the lines of the openStacks
   TestAssert "and its editor is there", exists(tEditor) and the backgroundColor of widget 1 of tEditor is "1,2,3"
   delete stack "revPropertyPopup test"
end TestAnOpenPopupStays

-- One that was closed is told nothing
on TestAClosedInspectorIsLeft
   local tInspector, tError
   put __Inspector("Custom") into tInspector
   __CloseInspectors
   try
      __Switch
   catch tError
   end try
   TestAssert "no error after it was closed", tError is empty
   TestAssert "and it stays closed", tInspector is not among the lines of the openStacks
end TestAClosedInspectorIsLeft
