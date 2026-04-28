from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    waiting_first_name = State()
    waiting_last_name = State()
    waiting_phone = State()
    confirmation = State()


class AdminChannelStates(StatesGroup):
    waiting_channel = State()


class AdminParticipantStates(StatesGroup):
    searching_user = State()
    waiting_note = State()


class AdminLeadStates(StatesGroup):
    waiting_note = State()


class BroadcastStates(StatesGroup):
    waiting_broadcast = State()
    broadcast_confirm = State()


class AdminAuthStates(StatesGroup):
    waiting_password = State()
