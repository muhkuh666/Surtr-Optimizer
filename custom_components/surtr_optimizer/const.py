"""Constants for Surtr Optimizer."""
DOMAIN = "surtr_optimizer"
VERSION = "0.1.0"

CONF_BURNER = "burner_entity"
CONF_RETURN = "return_entity"
CONF_MODULATION = "modulation_entity"
CONF_OUTSIDE = "outside_entity"
CONF_VALVE = "valve_entity"
CONF_GAS = "gas_entity"
CONF_COND_THRESHOLD = "cond_threshold"
CONF_ROOM = "room_temp"
CONF_LIMIT = "heat_limit"
CONF_GAS_FACTOR = "gas_factor"
CONF_NOMINAL_KW = "nominal_kw"
CONF_TAKT_GOOD = "takt_good_min"

DEFAULTS = {
    CONF_COND_THRESHOLD: 45.0,
    CONF_ROOM: 20.0,
    CONF_LIMIT: 15.0,
    CONF_GAS_FACTOR: 10.3,
    CONF_NOMINAL_KW: 0.0,
    CONF_TAKT_GOOD: 15.0,
}

# entity id suffixes used to pre-fill the config flow (Ism7MQTT naming)
SUGGEST = {
    CONF_BURNER: ("binary_sensor", "_brenner"),
    CONF_RETURN: ("sensor", "_ruecklauftemperatur"),
    CONF_MODULATION: ("sensor", "_modulationsgrad"),
    CONF_OUTSIDE: ("sensor", "_aussentemperatur"),
    CONF_VALVE: ("sensor", "_3wegeventil"),
}

ON_STATES = {"on", "ein", "an", "true", "1"}
WW_WORDS = ("warm", "ww", "speicher")
