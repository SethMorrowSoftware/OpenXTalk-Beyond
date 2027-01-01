/* Copyright (C) 2027 OXT-Beyond contributors.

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

// The player that "play videoClip" makes deletes itself when it stops. It
// also stops when its card closes while it plays, and nothing may be written
// to it then: MCPlayer::close() did, which could end the engine.

#include "gtest/gtest.h"

#include "prefix.h"

#include "globdefs.h"
#include "filedefs.h"
#include "objdefs.h"
#include "parsedef.h"

#include "card.h"
#include "cardlst.h"
#include "dispatch.h"
#include "globals.h"
#include "mcerror.h"
#include "osspec.h"
#include "player.h"
#include "sellst.h"
#include "stack.h"
#include "stacklst.h"
#include "stacksecurity.h"
#include "system.h"
#include "uidc.h"
#include "undolst.h"

#include <cstring>

// A player whose memory stays when it is deleted, full of one byte, so that
// it can be seen whether something was written to it after that
class ClipPlayer : public MCPlayer
{
public:
	static constexpr size_t kSize = 65536;
	static constexpr unsigned char kGone = 0xA5;
	static unsigned char *s_gone;

	static void *operator new(size_t p_size)
	{
		return p_size <= kSize ? ::operator new(kSize) : nullptr;
	}

	static void operator delete(void *p_memory)
	{
		memset(p_memory, kGone, kSize);
		s_gone = static_cast<unsigned char *>(p_memory);
	}
};

unsigned char *ClipPlayer::s_gone = nullptr;

// The parts of a running engine that a stack, a card and a player ask for.
// There is no screen, and no script runs
class player : public ::testing::Test
{
protected:
	void SetUp() override
	{
		ASSERT_TRUE(MCInitialize());
		if (MCsystem == nil)
			MCS_preinit();
		X_clear_globals();
		MCperror = new MCError;
		MCeerror = new MCError;
		MCDeletedObjectsSetup();
		MCundos = new MCUndolist;
		MCselected = new MCSellist;
		MCstacks = new MCStacklist(true);
		MCtodestroy = new MCStacklist(false);
		MCrecent = new MCCardlist;
		MCcstack = new MCCardlist;
		MCdispatcher = new MCDispatch;
		MCscreen = new MCUIDC;
		m_lockmessages = MClockmessages;
		MClockmessages = True;
	}

	void TearDown() override
	{
		// (a message starts the engine's timer, whose signal ends a program
		// that does not wait for it)
		MCS_alarm(0.0);
		MClockmessages = m_lockmessages;
		delete MCdispatcher;
		MCdispatcher = nil;
		MCDeletedObjectsTeardown();
		delete MCcstack;
		MCcstack = nil;
		delete MCrecent;
		MCrecent = nil;
		delete MCtodestroy;
		MCtodestroy = nil;
		delete MCstacks;
		MCstacks = nil;
		delete MCselected;
		MCselected = nil;
		delete MCscreen;
		MCscreen = nil;
		delete MCundos;
		MCundos = nil;
		delete MCeerror;
		MCeerror = nil;
		delete MCperror;
		MCperror = nil;
		MCFinalize();
	}

private:
	Boolean m_lockmessages = False;
};

TEST_F(player, of_a_clip_is_left_alone_when_it_has_stopped)
{
	MCStack *t_stack = nil;
	ASSERT_TRUE(MCStackSecurityCreateStack(t_stack));
	MCCard *t_card = new MCCard;
	t_stack -> appendcard(t_card);

	MCPlayer *t_player = new ClipPlayer;
	t_player -> setparent(t_card);
	t_player -> setfilename(MCSTR("clip"), MCSTR("no such file"), False);
	EXPECT_TRUE(t_player -> isdisposable());
	// (As it is while it plays. It is not opened first, which needs fonts)
	t_player -> setstate(True, CS_PREPARED);
	t_player -> close();

	ASSERT_NE(nullptr, ClipPlayer::s_gone);
	size_t t_changed = 0;
	for (size_t i = 0; i < ClipPlayer::kSize; i++)
		t_changed += ClipPlayer::s_gone[i] != ClipPlayer::kGone;
	EXPECT_EQ(0u, t_changed);

	::operator delete(ClipPlayer::s_gone);
	ClipPlayer::s_gone = nullptr;
	delete t_stack;
}
