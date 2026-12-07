/*
 * commands.c
 *
 *  Created on: 2026年7月23日
 *      Author: alk
 */
#include <stdint.h>
#include <stdlib.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
#include "FreeRTOS.h"
#include "task.h"
#include "../Inc/commands.h"
#include "../Inc/spi_shell.h"
#include "../Inc/gpio_shell.h"
#include "../Inc/arw_shell.h"

extern tCmdLineEntry g_sCmdTable[];

static char rtos_run_info[512]= {0};

int Cmd_help(int argc, char *argv[])
{
    tCmdLineEntry *pEntry;

    // Print some header text.
    printf("Supported modules:\r\n");
    printf("------------------\r\n");

    // Point at the beginning of the command table.
    pEntry = &g_sCmdTable[0];

    // Enter a loop to read each entry from the command table.  The
    // end of the table has been reached when the command name is NULL.
    while(pEntry->pcCmd)
    {
		if (pEntry->flag) {
			// Print the command name and the brief description.
			printf("%s\r\n", pEntry->pcHelp);
		}

        // Advance to the next entry in the table.
        pEntry++;
    }

    printf("Input '[module] help' to get the test info\r\n");

    // Return success.
    return(0);
}

int Cmd_mem_write_word(int argc, char *argv[])
{
    uint32_t value = 0;
    uint32_t addr = 0;

    if (argc != 3)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = strtoul(argv[2], NULL, 16);

	*((volatile unsigned int *)addr) = value;

    return 0;
}

int Cmd_mem_read_word(int argc, char *argv[])
{
    uint32_t value;
    uint32_t addr;

    if (argc != 2)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = *((volatile unsigned int *)addr);
    printf("0x%lx = 0x%08lx\r\n", addr, value);

    return 0;
}

int Cmd_mem_write_short(int argc, char *argv[])
{
    uint16_t value = 0;
    uint32_t addr = 0;

    if (argc != 3)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = strtoul(argv[2], NULL, 16);

	*((volatile unsigned short int *)addr) = value;

    return 0;
}

int Cmd_mem_read_short(int argc, char *argv[])
{
    uint16_t value;
    uint32_t addr;

    if (argc != 2)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = *((volatile unsigned short int *)addr);
    printf("0x%lx = 0x%08x\r\n", addr, value);

    return 0;
}

int Cmd_mem_write_byte(int argc, char *argv[])
{
    uint8_t value = 0;
    uint32_t addr = 0;

    if (argc != 3)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = strtoul(argv[2], NULL, 16);
	*((volatile unsigned char *)addr) = value;

    return 0;
}

int Cmd_mem_read_byte(int argc, char *argv[])
{
    uint8_t value;
    uint32_t addr;

    if (argc != 2)
    {
    	printf("Invalid command or parameters\r\n");
		return 0;
    }

    addr = strtoul(argv[1], NULL, 16);
    value = *((volatile unsigned char *)addr);
    printf("0x%lx = 0x%02x\r\n", addr, value);

    return 0;
}

int Cmd_read_mem(int argc, char *argv[])
{
    if (argc != 3) {
        printf("[error]arg num is invalid\r\n");
        return -1;
    }

    int size = strlen(argv[1]);

    if (size != 8) {
        printf("[error]arg length is invalid\r\n");
        return -1;
    }

    size = strlen(argv[2]);
    int num = 1;
    if (size == 1  && argv[2][0] >= '1' && argv[2][0] <= '9') {
        num = argv[2][0] - '0';
    } else if (size == 2  && argv[2][0] >= '1' && argv[2][0] <= '6'
        && argv[2][1] >= '0' && argv[2][1] <= '9') {
        num = (argv[2][0] - '0') * 10 + (argv[2][1] - '0');
        if (num > 64) {
            printf("[error]arg2 is a number between 1 and 64\r\n");
            return -1;
        }
    } else {
        printf("[error]arg2 is a number between 1 and 64\r\n");
        return -1;
    }

    unsigned int i;
    char *c = argv[1];
    unsigned int sum = 0;
    for (i = 0; i < 8; i++) {
        if (c[i] >= '0' && c[i] <= '9') {
            sum += (c[i] - '0') << (4 * (7 - i));
        } else if (c[i] >= 'a' && c[i] <= 'f') {
            sum += (c[i] - 'a' + 10) << (4 * (7 - i));
        } else if (c[i] >= 'A' && c[i] <= 'F') {
            sum += (c[i] - 'A' + 10) << (4 * (7 - i));
        } else {
            printf("invalid char\r\n");
            return -1;
        }
    }

    sum = sum & 0xFFFFFFFC;
    unsigned int *p = (unsigned int *)sum;
    unsigned int row = (num + 3)/ 4;
    unsigned int col = num % 4;
    unsigned int j;

    for (i = 0; i < row -1; i++) {
        printf("[%08x] : ", sum);
        for (j = 0; j < 4; j++) {

            unsigned int rdData = *(volatile unsigned int*)p++;
            printf("%08x  ", rdData);
        }
        printf("\r\n");
        sum += 16;
    }

    if (col == 0) col = 4;

    for (; i < row; i++) {
        printf("[%08x] : ", sum);
        for (j = 0; j < col; j++) {

            unsigned int rdData = *(volatile unsigned int*)p++;
            printf("%08x  ", rdData);
        }
        printf("\r\n");
        sum += 16;
    }

    return 0;
}

int Cmd_write_mem(int argc, char *argv[])
{
    if (argc != 3) {
        printf("[error]arg num is invalid\r\n");
        return -1;
    }

    int size = strlen(argv[1]);

    if (size != 8) {
        printf("[error]arg length is invalid\r\n");
        return -1;
    }

    unsigned int i;
    char *c = argv[1];
    unsigned int sum = 0;
    for (i = 0; i < 8; i++) {
        if (c[i] >= '0' && c[i] <= '9') {
            sum += (c[i] - '0') << (4 * (7 - i));
        } else if (c[i] >= 'a' && c[i] <= 'f') {
            sum += (c[i] - 'a' + 10) << (4 * (7 - i));
        } else if (c[i] >= 'A' && c[i] <= 'F') {
            sum += (c[i] - 'A' + 10) << (4 * (7 - i));
        } else {
            printf("invalid char\r\n");
            return -1;
        }
    }

    sum = sum & 0xFFFFFFFC;
    unsigned int *p = (unsigned int *)sum;


    size = strlen(argv[2]);

    if (size != 8) {
        printf("[error]arg length is invalid\r\n");
        return -1;
    }

    c = argv[2];
    sum = 0;
    for (i = 0; i < 8; i++) {
        if (c[i] >= '0' && c[i] <= '9') {
            sum += (c[i] - '0') << (4 * (7 - i));
        } else if (c[i] >= 'a' && c[i] <= 'f') {
            sum += (c[i] - 'a' + 10) << (4 * (7 - i));
        } else if (c[i] >= 'A' && c[i] <= 'F') {
            sum += (c[i] - 'A' + 10) << (4 * (7 - i));
        } else {
            printf("invalid char\r\n");
            return -1;
        }
    }

    unsigned int wdata = sum;

    *(volatile unsigned int *)p = wdata;

    return 0;
}

int Cmd_rtos_read_status_test(int argc, char *argv[])
{
    printf("%-19sSTATS\tPRIO\tSTACK\tID\r\n","TASK");
    vTaskList((char*)(&rtos_run_info[0]));
    printf("%s\r\n", rtos_run_info);

    return 0;
}

/******** shell cmd table *********/
tCmdLineEntry g_sCmdTable[] = {
    { "help", Cmd_help, "Print the list of all available commands", false },
	{ "status", Cmd_rtos_read_status_test, "status", true },

	{ "spi", Cmd_spi_test, "spi", true },
	{ "gpio", Cmd_gpio_test, "gpio", true },
	{ "arw", Cmd_arw, "arw", true },

    { "w32", Cmd_mem_write_word, "w32", true },
    { "r32", Cmd_mem_read_word, "r32", true },
	{ "w16", Cmd_mem_write_short, "w16", true },
    { "r16", Cmd_mem_read_short, "r16", true },
    { "w8", Cmd_mem_write_byte, "w8", true },
    { "r8", Cmd_mem_read_byte, "r8", true },
    { "m", Cmd_write_mem, "m", true},
    { "d", Cmd_read_mem, "d", true},

    { 0, 0, 0 }
};
