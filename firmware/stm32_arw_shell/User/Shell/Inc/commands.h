/*
 * commands.h
 *
 *  Created on: 2026年7月23日
 *      Author: alk
 */

#ifndef SHELL_INC_COMMANDS_H_
#define SHELL_INC_COMMANDS_H_

#define CMDLINE_MAX_ARGS               24
#define CMD_BUF_SIZE                   160

#define CMDLINE_BAD_CMD                (-1)
#define CMDLINE_INVALIA_ARGS           (-2)
#define CMDLINE_RUN_FAIL               (-3)

typedef int (*pfnCmdLine)(int argc, char *argv[]);

typedef struct
{
    const char *pcCmd;
    pfnCmdLine pfnCmd;
    const char *pcHelp;
	unsigned char flag;
}
tCmdLineEntry;

struct module_test_type{
	const char *cmd;
	pfnCmdLine pCmd;
};

#endif /* SHELL_INC_COMMANDS_H_ */
