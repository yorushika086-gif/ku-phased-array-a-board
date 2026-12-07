/*
 * spi_cmd.c
 *
 *  Created on: 2026年7月24日
 *      Author: alk
 */

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../Inc/spi_shell.h"
#include "../Inc/commands.h"
#include "../../Hal/Inc/arw97521_board.h"
#include "stm32g4xx_hal.h"
#include "main.h"

extern SPI_HandleTypeDef hspi1;

static int Cmd_spi_write(int argc, char *argv[])
{
	uint8_t val[8] = { 0 };
	int i = 0;

	 if(argc == 3){
		 if(*argv[2] == '?'){
			 printf("Usage: spi wr [...]\r\n"
	                "  ...: send data, max 8 byte\r\n");
	            return 0;
	        }
	    }

	for (i = 0; i < argc - 2; i++) {
		val[i] = strtoul(argv[i + 2], NULL, 16);
	}

	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_RESET);
	HAL_SPI_Transmit(&hspi1, (const uint8_t*)val, argc - 2, 1000);
	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
	printf("spi write test finish\r\n");

	return 0;
}

static int Cmd_spi_read(int argc, char *argv[])
{
	uint8_t val[8] = { 0 };
	int size = 1;
	int i = 0;

	 if(argc == 3){
		 if(*argv[2] == '?'){
			 printf("Usage: spi rd [op1]\r\n"
	                "  op1: read data size, max 8 byte\r\n");
			 return 0;
		 } else {
			 size = atoi(argv[2]);
		 }
	}

	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_RESET);
	HAL_SPI_Receive(&hspi1, val, size, 1000);
	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
	for (i = 0; i < size; i++) {
		printf("val[%d] = 0x%x\r\n", i, val[i]);
	}

	printf("spi read test finish\r\n");

	return 0;
}

static int Cmd_spi_write_and_read(int argc, char *argv[])
{
	uint8_t val[4] = { 0xFF, 0xFF, 0xFF, 0xFF };
	uint8_t ret[4] = { 0 };
	int i = 0;

	if(argc == 3){
		if(*argv[2] == '?'){
			printf("Usage: spi w&r [...]\r\n"
				   "  ...: write data, max 4 byte\r\n");
			return 0;
		}
	}

	for (i = 0; i < argc - 2; i++) {
		val[i] = strtoul(argv[i + 2], NULL, 16);
	}

	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_RESET);
	HAL_SPI_TransmitReceive(&hspi1, (const uint8_t*)val, ret, 4, 1000);
	HAL_GPIO_WritePin(MPU_SPI_CS_GPIO_Port, MPU_SPI_CS_Pin, GPIO_PIN_SET);
	for (i = 0; i < 4; i++) {
		printf("ret[%d] = 0x%x\r\n", i, ret[i]);
	}

	return 0;
}

static int Cmd_spi_arw_write(int argc, char *argv[])
{
	uint8_t val[8] = { 0 };
	int i = 0;
	uint32_t addr = 0;
	uint32_t reg = 0;

	if(argc == 3){
		if(*argv[2] == '?'){
			printf("Usage: spi aw [op1] [op2] [...]\r\n"
					"  op1: write addr\r\n"
					"  op2: write reg\r\n"
	                "  ...: send data, max 8 byte\r\n");
			return 0;
		}
	 }

	if (argc < 5)
		return CMDLINE_INVALIA_ARGS;

	addr = strtoul(argv[2], NULL, 16);
	reg = strtoul(argv[3], NULL, 16);
	for (i = 0; i < argc - 4; i++) {
		val[i] = strtoul(argv[i + 4], NULL, 16);
	}

	arw97521_spi_write(addr, reg, val, argc - 4);
	printf("spi write test finish\r\n");

	return 0;
}

static int Cmd_spi_arw_read(int argc, char *argv[])
{
	uint8_t val[8] = { 0 };
	int i = 0;
	uint32_t addr = 0;
	uint32_t reg = 0;
	uint32_t len = 0;

	if(argc == 3){
		if(*argv[2] == '?'){
			printf("Usage: spi ar [op1] [op2] [op3]\r\n"
					"  op1: read addr\r\n"
					"  op2: read reg\r\n"
	                "  op3: read data, max 8 byte\r\n");
			return 0;
		}
	 }

	if (argc != 5)
		return CMDLINE_INVALIA_ARGS;

	addr = strtoul(argv[2], NULL, 16);
	reg = strtoul(argv[3], NULL, 16);
	len = atoi(argv[4]);

	arw97521_spi_read(addr, reg, val, len);
	for (i = 0; i < len; i++) {
		printf("val[%d] = 0x%x\r\n", i, val[i]);
	}

	printf("spi read test finish\r\n");

	return 0;
}

static int spi_test_help(int argc, char *argv[])
{
	printf("Usage:\r\n"

		"spi wr  [...]\tspi write\r\n"
		"spi rd  [op1]\tspi read\r\n"
		"spi w&r [op1]\tspi write & read\r\n"

		"spi aw  [...]\tawr spi write\r\n"
		"spi ar  [op1]\tawr spi read\r\n"

		"op1: Input '?' to get more infomation about this cmd\r\n");

	return 0;
}

/* SPI test CMD table */
static struct module_test_type g_spi_test_table[] = {
	{ "help", spi_test_help },
	{ "?", spi_test_help },

    { "wr", Cmd_spi_write},
    { "rd", Cmd_spi_read},
	{ "w&r", Cmd_spi_write_and_read},

	{ "aw", Cmd_spi_arw_write},
	{ "ar", Cmd_spi_arw_read},

	{ 0, 0},
};

int Cmd_spi_test(int argc, char *argv[])
{
	int i = 0;

	if (argc < 2) {
		return CMDLINE_INVALIA_ARGS;
	}

	for(i = 0; g_spi_test_table[i].cmd; i++) {
		if(!strcmp(argv[1], g_spi_test_table[i].cmd))
			return(g_spi_test_table[i].pCmd(argc, argv));
	}

	printf("no test!\n");
	return 0;
}
