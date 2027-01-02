script "TestMenubarDockPanel"
/*
Copyright (C) 2027 OXT-Beyond contributors.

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

-- Where the IDE's menu bar goes on a screen with a panel or a taskbar at the
-- top or at the left (revMenubarDockPlace and revMenubarTopWithTitleBar in
-- ide/Toolset/palettes/menubar/revmenubar.livecodescript, called by
-- mbWindowDecorations and mbTitleBarOnScreen). The docked bar was always put
-- at the top of the screen, so on the Raspberry Pi it opened under the
-- system's taskbar, and there its title bar did not help either (forum,
-- LittleNemo, 0.2.10-experimental.4). These check that it is docked below the
-- panel, that a title bar begins below it too, and that every place on a
-- screen with no such panel stays as it was.
--
-- The menu bar's script has syntax that compiles only in the IDE, so the two
-- handlers are compiled on their own, from its file, as the script of a
-- button.

local sLibrary

on TestSetup
   local tText, tStart, tEnd, tEndText
   put textDecode(url ("binfile:" & TestGetIDERepositoryPath() & \
         "/Toolset/palettes/menubar/revmenubar.livecodescript"), "UTF-8") into tText
   -- (a checkout on Windows ends its lines with CR LF)
   replace numToChar(13) & numToChar(10) with return in tText
   put offset(return & "function revMenubarDockPlace", tText) into tStart
   put "end revMenubarTopWithTitleBar" into tEndText
   put offset(return & tEndText, tText, tStart) into tEnd
   if tStart is 0 or tEnd is 0 then
      throw "the panel handlers are not there"
   end if
   create stack "TestMenubarDockPanelStack"
   set the defaultStack to "TestMenubarDockPanelStack"
   create button "library"
   put the long id of button "library" into sLibrary
   set the script of sLibrary to char tStart + 1 to tStart + tEnd + length(tEndText) of tText
   TestAssert "the handlers compile", the result is empty
end TestSetup

on TestTeardown
   if there is a stack "TestMenubarDockPanelStack" then delete stack "TestMenubarDockPanelStack"
end TestTeardown

private function __Dock pPlace, pWorkingStart, pWasWindow
   dispatch function "revMenubarDockPlace" to sLibrary with pPlace, pWorkingStart, pWasWindow
   return the result
end __Dock

private function __Framed pTop, pFrameTop, pWorkingTop
   dispatch function "revMenubarTopWithTitleBar" to sLibrary with pTop, pFrameTop, pWorkingTop
   return the result
end __Framed

private function __Before pOldRect, pNewRect, pWasWindow
   dispatch function "revMenubarRectBeforePanel" to sLibrary with pOldRect, pNewRect, pWasWindow
   return the result
end __Before

--------------------------------------------------------------------------------

on TestDockedWithNoPanel
   -- As before: the edge of the screen within 60 of it, otherwise it stays
   local tPlace
   repeat for each item tPlace in "0,1,32,59,-5,-300"
      TestAssert "place" && tPlace && "goes to the edge", __Dock(tPlace, 0, false) is 0
      TestAssert "place" && tPlace && "goes to the edge, from a window", __Dock(tPlace, 0, true) is 0
   end repeat
   repeat for each item tPlace in "60,61,69,300,1920"
      TestAssert "place" && tPlace && "stays", __Dock(tPlace, 0, false) is tPlace
      TestAssert "place" && tPlace && "stays, from a window", __Dock(tPlace, 0, true) is tPlace
   end repeat
end TestDockedWithNoPanel

on TestDockedBelowAPanel
   -- The Raspberry Pi's taskbar, 36 high, at the top
   TestAssert "the top of the screen", __Dock(0, 36, false) is 36
   TestAssert "below the panel", __Dock(36, 36, false) is 36
   TestAssert "just below it", __Dock(59, 36, false) is 36
   TestAssert "a place a user chose", __Dock(60, 36, false) is 60
   -- (63: the panel and a title bar of 27, that labwc gives no height of)
   TestAssert "a bar that was a window below the panel", __Dock(63, 36, true) is 36
   TestAssert "and one that was further down", __Dock(96, 36, true) is 96
   -- GNOME's top bar, where GNOME puts it itself
   TestAssert "GNOME", __Dock(0, 32, false) is 32
   TestAssert "GNOME, from a window", __Dock(37, 32, true) is 32
end TestDockedBelowAPanel

on TestDockedWithNoUsablePanel
   -- Another screen's working area, or none: as with no panel
   TestAssert "no working area", __Dock(0, empty, false) is 0
   TestAssert "not a number", __Dock(0, "x", false) is 0
   TestAssert "a screen further right", __Dock(0, 1920, false) is 0
   TestAssert "a screen above", __Dock(0, -1080, false) is 0
   TestAssert "a place on a screen further right", __Dock(1920, 1920, false) is 1920
   TestAssert "no place", __Dock(empty, 36, false) is empty
end TestDockedWithNoUsablePanel

on TestWhereTheBarWasForTheToolsPalette
   TestAssert "it came down from the edge of the screen", \
         __Before("0,0,999,75", "0,36,999,111", false) is "0,0,999,75"
   TestAssert "it did not move", __Before("0,36,999,111", "0,36,999,111", false) is empty
   TestAssert "it went up", __Before("0,50,999,125", "0,36,999,111", false) is empty
   -- a window's place says nothing of where the docked bar was
   TestAssert "it was a window", __Before("160,63,1159,138", "0,36,999,111", true) is "0,0,999,75"
   TestAssert "no old rect", __Before(empty, "0,36,999,111", false) is empty
   TestAssert "no new rect", __Before("0,0,999,75", empty, true) is empty
end TestWhereTheBarWasForTheToolsPalette

on TestTitleBarBelowAPanel
   TestAssert "a title bar above the screen", __Framed(0, -27, 36) is 63
   TestAssert "one under the panel", __Framed(27, 0, 36) is 63
   TestAssert "one below the panel stays", __Framed(63, 36, 36) is 63
   TestAssert "and one further down", __Framed(300, 273, 36) is 300
   TestAssert "a title bar above a screen with no panel", __Framed(0, -27, 0) is 27
   TestAssert "one at the top of that screen stays", __Framed(27, 0, 0) is 27
end TestTitleBarBelowAPanel

on TestTitleBarOfNoKnownHeight
   -- labwc gives the window's frame no height
   TestAssert "the top of the screen", __Framed(0, 0, 36) is 68
   TestAssert "under the panel", __Framed(36, 36, 36) is 68
   TestAssert "below the panel stays", __Framed(63, 63, 36) is 63
   TestAssert "the least title bar stays", __Framed(56, 56, 36) is 56
   TestAssert "no panel, the top of the screen", __Framed(0, 0, 0) is 32
   TestAssert "no panel, below its title bar", __Framed(27, 27, 0) is 27
end TestTitleBarOfNoKnownHeight

on TestTitleBarLeftAlone
   TestAssert "a screen above", __Framed(-800, -827, 36) is -800
   TestAssert "a frame that is no title bar", __Framed(0, -140, 36) is 0
   TestAssert "a frame below its contents", __Framed(0, 10, 36) is 0
   TestAssert "no working area", __Framed(0, -27, empty) is 0
   TestAssert "no frame", __Framed(0, empty, 36) is 0
   TestAssert "no top", __Framed(empty, 0, 36) is empty
end TestTitleBarLeftAlone
