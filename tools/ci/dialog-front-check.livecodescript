script "OXTDialogFrontCheck"
/*
Copyright (C) 2026 OXT-Beyond contributors.

This file is part of OXT-Beyond.

OXT-Beyond is free software; you can redistribute it and/or modify it under
the terms of the GNU General Public License v3 as published by the Free
Software Foundation.

OXT-Beyond is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
details.

You should have received a copy of the GNU General Public License
along with OXT-Beyond.  If not see <http://www.gnu.org/licenses/>.  */

-- Run by tools/ci/dialog_front_check.py, which says what it is for, under
-- Xvfb. It runs as the development engine's home stack (copied to
-- <folder>/Startup.rev with REV_TOOLS_PATH set to <folder>).
--
-- $OXT_DFC_DIR is a folder. The script opens two stacks, "owner" and "other",
-- and then a third as a modal dialog, which it closes again, and then the
-- desktop's own file dialog, which the driver closes. It adds "WINDOW <name>
-- <window>" to log.txt there for each of the three, "CLOSED dialog" and
-- "CLOSED file" after each dialog, and "HEARD <message> <name>" when a stack is
-- told that it got or lost the keyboard. Before the first dialog, before it
-- closes that and at the end it waits for the file "seen", and removes it. At
-- the end it adds "DONE", or "ERROR <text>".

constant kPrefix = "OXTDialogFront_"

local sDir

on startup
   put $OXT_DFC_DIR into sDir
   try
      dfcStack "other", "600,100,900,400"
      dfcStack "owner", "100,100,500,400"
      go stack (kPrefix & "other")
      go stack (kPrefix & "owner")
      wait 500 milliseconds with messages
      dfcLog "WINDOW owner" && the windowID of stack (kPrefix & "owner")
      dfcLog "WINDOW other" && the windowID of stack (kPrefix & "other")
      dfcWait

      dfcStack "dialog", "200,200,400,300"
      send "dfcOpened" to me in 300 milliseconds
      modal stack (kPrefix & "dialog")
      dfcLog "CLOSED dialog"

      set the defaultStack to kPrefix & "owner"
      answer file "OXTDialogFrontFile"
      dfcLog "CLOSED file"
      dfcWait
      dfcLog "DONE"
   catch tError
      dfcLog "ERROR" && line 1 of tError
   end try
   quit
end startup

on dfcOpened
   dfcLog "WINDOW dialog" && the windowID of stack (kPrefix & "dialog")
   dfcWait
   close stack (kPrefix & "dialog")
end dfcOpened

private command dfcWait
   repeat until there is a file (sDir & "/seen")
      wait 50 milliseconds with messages
   end repeat
   delete file (sDir & "/seen")
end dfcWait

on suspendStack
   dfcHeard "suspendStack"
end suspendStack

on resumeStack
   dfcHeard "resumeStack"
end resumeStack

private command dfcHeard pMessage
   local tName
   put the short name of the owner of the target into tName
   if word 1 of the name of the target is "stack" then put the short name of the target into tName
   if tName begins with kPrefix then dfcLog "HEARD" && pMessage && char (the number of chars of kPrefix + 1) to -1 of tName
end dfcHeard

private command dfcStack pName, pRect
   create invisible stack (kPrefix & pName)
   set the rect of stack (kPrefix & pName) to pRect
   set the visible of stack (kPrefix & pName) to true
end dfcStack

private command dfcLog pLine
   put pLine & return after URL ("file:" & sDir & "/log.txt")
end dfcLog
