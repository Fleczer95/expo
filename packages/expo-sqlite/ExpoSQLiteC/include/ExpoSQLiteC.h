#include <expo_sqlite_config.h>

#if EXPO_SQLITE_USE_SQLCIPHER
#include "../../vendor/sqlcipher/sqlite3.h"
#else
#include "../../vendor/sqlite3/sqlite3.h"
#endif
