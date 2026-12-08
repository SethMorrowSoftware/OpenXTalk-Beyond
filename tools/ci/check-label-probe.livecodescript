script "OXTCheckLabelProbe"
-- Diagnostic (temporary): check boxes and radio buttons drawn by a Mac
-- engine, with the label's ink and the box's ink measured row by row.
-- Writes lines to $OXT_PROBE_DIR/log.txt and PNGs beside it.

command logLine pText
   put pText & return after URL ("binfile:" & $OXT_PROBE_DIR & "/log.txt")
end logLine

on openStack
   send "runProbe" to me in 300 milliseconds
end openStack

-- rows of the image (from a snapshot of pRect) holding ink between columns
-- pFrom and pTo: "first,last" or empty
function inkRows pData, pW, pH, pFrom, pTo, pBg
   local tFirst, tLast, tOff, r, g, b
   put empty into tFirst
   repeat with y = 0 to pH - 1
      repeat with x = pFrom to min(pTo, pW - 1)
         put (y * pW + x) * 4 into tOff
         put byteToNum(byte tOff + 2 of pData) into r
         put byteToNum(byte tOff + 3 of pData) into g
         put byteToNum(byte tOff + 4 of pData) into b
         if abs(r - item 1 of pBg) + abs(g - item 2 of pBg) + abs(b - item 3 of pBg) > 90 then
            if tFirst is empty then put y into tFirst
            put y into tLast
            exit repeat
         end if
      end repeat
   end repeat
   if tFirst is empty then return empty
   return tFirst & "," & tLast
end inkRows

-- columns with ink
function inkCols pData, pW, pH, pBg
   local tCols, tOff, r, g, b, tHas
   repeat with x = 0 to pW - 1
      put false into tHas
      repeat with y = 0 to pH - 1
         put (y * pW + x) * 4 into tOff
         put byteToNum(byte tOff + 2 of pData) into r
         put byteToNum(byte tOff + 3 of pData) into g
         put byteToNum(byte tOff + 4 of pData) into b
         if abs(r - item 1 of pBg) + abs(g - item 2 of pBg) + abs(b - item 3 of pBg) > 90 then
            put true into tHas
            exit repeat
         end if
      end repeat
      if tHas then put "#" after tCols else put "." after tCols
   end repeat
   return tCols
end inkCols

on runProbe
   local tDir, tRect, tSizes, tKinds, tX, tY, tName, tBtn, tData, tW, tH, tBg, tCols, tBoxEnd, tLabelStart, tBox, tLabel
   put $OXT_PROBE_DIR into tDir
   try
      logLine "INFO version=" & the version & " build=" & the buildNumber & " platform=" & the platform & " systemVersion=" & the systemVersion & " processor=" & the processor & " appearance=" & the systemAppearance
      logLine "INFO stack textSize=[" & the textSize of me & "] effective=" & the effective textSize of me & " textFont=[" & the textFont of me & "] effective=" & the effective textFont of me & " lookAndFeel=" & the lookAndFeel & " screenPixelScale=" & the screenPixelScale
      set the rect of me to 40,60,40+760,60+520
      set the backgroundColor of me to "255,255,255"
      put "255,255,255" into tBg
      create button "probe0"
      set the style of it to "checkbox"
      logLine "INFO new checkbox textSize=[" & the textSize of it & "] effective=" & the effective textSize of it & " height=" & the height of it & " effective textFont=" & the effective textFont of it & " margins=" & the margins of it
      delete button "probe0"
      put "10,11,12,13,14,16,18" into tSizes
      put "checkbox 18,checkbox 23,radioButton 18,radioButton 23,checkbox 23 on,radioButton 23 on" into tKinds
      put 10 into tY
      repeat for each item tSize in tSizes
         put 10 into tX
         repeat for each item tKind in tKinds
            put "b" & tSize & "_" & replaceText(tKind, " ", "_") into tName
            create button tName
            set the style of button tName to word 1 of tKind
            set the textSize of button tName to tSize
            set the label of button tName to "Label" && tSize
            set the showName of button tName to true
            set the rect of button tName to tX, tY, tX + 118, tY + word 2 of tKind
            if word 3 of tKind is "on" then set the hilite of button tName to true
            add 124 to tX
         end repeat
         if tSize > 14 then add 36 to tY else add 30 to tY
      end repeat
      wait 500 milliseconds with messages
      import snapshot from rect (0,0,760,520) of window (the windowID of me)
      export last image to file (tDir & "/card-screen.png") as PNG
      delete last image
      export snapshot from this card to file (tDir & "/card-offscreen.png") as PNG
      repeat with i = 1 to the number of buttons of me
         put the rect of button i of me into tRect
         create image "snap"
         import snapshot from rect tRect of me
         put the imageData of last image into tData
         put the width of last image into tW
         put the height of last image into tH
         delete last image
         delete image "snap"
         put inkCols(tData, tW, tH, tBg) into tCols
         -- the box: the first run of ink; the label: ink after the first gap of 3+
         put offset("#", tCols) into tBoxEnd
         put empty into tBox
         put empty into tLabel
         if tBoxEnd > 0 then
            local tGap
            put offset("...", tCols, tBoxEnd) into tGap
            if tGap > 0 then
               put tBoxEnd + tGap into tLabelStart
               put inkRows(tData, tW, tH, tBoxEnd - 1, tBoxEnd + tGap - 1, tBg) into tBox
               put inkRows(tData, tW, tH, tLabelStart, tW - 1, tBg) into tLabel
            end if
         end if
         logLine "BTN" && the short name of button i of me && "rect=" & tRect && "box=[" & tBox & "] label=[" & tLabel & "] cols=" & tCols
      end repeat
   catch tError
      logLine "ERROR" && tError && "|" && the executionContexts
   end try
   logLine "QUIT"
   quit
end runProbe
