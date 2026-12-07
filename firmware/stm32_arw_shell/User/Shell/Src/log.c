/*
 * log.c
 *
 *  Created on: 2026年7月22日
 *      Author: alk
 */
#include <stdio.h>
#include "stm32g4xx_hal.h"
#include "../Inc/log.h"

extern UART_HandleTypeDef huart1;

int _write(int file, char *ptr, int len)
{
	HAL_UART_Transmit(&huart1, (uint8_t *)ptr, len, HAL_MAX_DELAY);
	return len;
}

void put_char(char str)
{
	char tmp = '\r';

    if (str == '\r')
	    return;

	if(str == '\n')
		HAL_UART_Transmit(&huart1, (const uint8_t *)&tmp, 1, 0);

	HAL_UART_Transmit(&huart1, (const uint8_t *)&str, 1, 0);
}
