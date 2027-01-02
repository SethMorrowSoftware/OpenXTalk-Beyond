script "IDESaveAsFormatOffered"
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

-- OXT-Beyond: the type that File > Save As offers first. An everyday
-- .oxtstack is in the 7.0 format on disk, because the engine writes a stack
-- that needs nothing newer in that format, and it was offered "Legacy
-- LiveCode Stack (7.0)", not "OpenXTalk Stack" (empty here).

on TestAnOxtstackIsOfferedOpenXTalkStack
   TestAssert "7.0, and needs no more", revIDESaveAsFormatOffered("7.0", "/s/x.oxtstack", "7.0") is empty
   TestAssert "7.0, and needs less", revIDESaveAsFormatOffered("7.0", "/s/x.oxtstack", "2.4") is empty
   TestAssert "8.0", revIDESaveAsFormatOffered("8.0", "/s/x.oxtstack", "8.0") is empty
   TestAssert "a capital extension", revIDESaveAsFormatOffered("7.0", "/s/X.OXTSTACK", "7.0") is empty
end TestAnOxtstackIsOfferedOpenXTalkStack

on TestAnOxtstackThatOutgrew7IsStillOffered7
   TestAssert "needs 8.0", revIDESaveAsFormatOffered("7.0", "/s/x.oxtstack", "8.0") is "7.0"
   TestAssert "needs 8.1", revIDESaveAsFormatOffered("7.0", "/s/x.oxtstack", "8.1") is "7.0"
end TestAnOxtstackThatOutgrew7IsStillOffered7

on TestEveryOtherFileIsOfferedItsOwnFormat
   repeat for each item tFormat in "2.4,2.7,5.5,7.0,8.0,8.1"
      TestAssert ".livecode" && tFormat, \
            revIDESaveAsFormatOffered(tFormat, "/s/x.livecode", "2.4") is tFormat
      TestAssert ".rev" && tFormat, revIDESaveAsFormatOffered(tFormat, "/s/x.rev", "2.4") is tFormat
   end repeat
   TestAssert "a stack with no file yet", revIDESaveAsFormatOffered(empty, empty, "7.0") is empty
   repeat for each item tFormat in "2.4,2.7,5.5"
      TestAssert "an old format in a .oxtstack" && tFormat, \
            revIDESaveAsFormatOffered(tFormat, "/s/x.oxtstack", "2.4") is tFormat
   end repeat
end TestEveryOtherFileIsOfferedItsOwnFormat

-- What makes the two types the same for an everyday stack: it is in the 7.0
-- format after a save with 8.0 too
on TestTheFileIsTheSameWithEitherType
   local tFile, tStack, tHeads
   put the tempName into tFile
   put "SaveAsFormatOffered" && the milliseconds into tStack
   create invisible stack tStack
   create field "f" in card 1 of stack tStack
   repeat for each item tFormat in "7.0,8.0"
      save stack tStack as tFile with format tFormat
      put the result into tHeads[tFormat]["result"]
      open file tFile for binary read
      read from file tFile for 8
      put it into tHeads[tFormat]["head"]
      close file tFile
      delete file tFile
   end repeat
   delete stack tStack
   TestAssert "both are saved", tHeads["7.0"]["result"] is empty and tHeads["8.0"]["result"] is empty
   TestAssert "asked for 7.0", tHeads["7.0"]["head"] is "REVO7000"
   TestAssert "asked for 8.0", tHeads["8.0"]["head"] is "REVO7000"
end TestTheFileIsTheSameWithEitherType
