/*
 * gpio_shell.c
 *
 *  Created on: 2026年8月5日
 *      Author: alk
 */

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../Inc/gpio_shell.h"
#include "../Inc/commands.h"
#include "stm32g4xx_hal.h"
#include "main.h"

static int Cmd_gpio_output(int argc, char *argv[])
{
	uint8_t pin = 0;
	uint8_t level = 0;
	GPIO_TypeDef *GPIOx = MPU_SPI_CS_GPIO_Port;
	uint16_t GPIO_Pin = MPU_SPI_CS_Pin;

	 if(argc == 3){
		 if(*argv[2] == '?'){
			 printf("Usage: gpio out [op1] [op2]\r\n"
	                "[op1]: pin, 0:SPI_CS; 1:GLOBAL_TR; 2:TX_LOAD; 3:RX_LOAD\r\n"
			 	 	"[op2]: level, 0:low; 1:high\r\n");
			 return 0;
		 }
	}

	if(argc == 4){
		pin = atoi(argv[2]);
		level = atoi(argv[3]);
	}

	switch (pin) {
	case 0:
		GPIOx = MPU_SPI_CS_GPIO_Port;
		GPIO_Pin = MPU_SPI_CS_Pin;
		break;
	case 1:
		GPIOx = MCU_GLOBAL_TR_GPIO_Port;
		GPIO_Pin = MCU_GLOBAL_TR_Pin;
		break;
	case 2:
		GPIOx = MCU_TX_LOAD_EN_GPIO_Port;
		GPIO_Pin = MCU_TX_LOAD_EN_Pin;
		break;
	case 3:
		GPIOx = MCU_RX_LOAD_EN_GPIO_Port;
		GPIO_Pin = MCU_RX_LOAD_EN_Pin;
		break;
	default:
		break;
	}

	HAL_GPIO_WritePin(GPIOx, GPIO_Pin, level);
	printf("gpio output test finish\r\n");

	return 0;
}

static int gpio_test_help(int argc, char *argv[])
{
	printf("Usage:\r\n"

		"gpio out [op1] [op2]\tgpio output test\r\n"

		"op1: Input '?' to get more infomation about this cmd\r\n");

	return 0;
}

/* GPIO test CMD table */
static struct module_test_type g_gpio_test_table[] = {
	{ "help", gpio_test_help },
	{ "?", gpio_test_help },

    { "out", Cmd_gpio_output},

	{ 0, 0},
};

int Cmd_gpio_test(int argc, char *argv[])
{
	int i = 0;

	if (argc < 2) {
		return CMDLINE_INVALIA_ARGS;
	}

	for(i = 0; g_gpio_test_table[i].cmd; i++) {
		if(!strcmp(argv[1], g_gpio_test_table[i].cmd))
			return(g_gpio_test_table[i].pCmd(argc, argv));
	}

	printf("no test!\n");
	return 0;
}
