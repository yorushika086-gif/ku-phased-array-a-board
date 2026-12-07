/*
 * uart_cmd.h
 *
 *  Created on: 2026年7月22日
 *      Author: alk
 */

#ifndef SHELL_INC_UART_SHELL_H_
#define SHELL_INC_UART_SHELL_H_

#define UART_RX_BUFFER_SIZE            1024
#define UART_RX_TEMP_BUFFER_SIZE       8

extern unsigned char g_tempUARTRxBuffer[UART_RX_TEMP_BUFFER_SIZE];

void UART_RxBuffer_Handler(unsigned int size);
void uart_task(void);

#endif /* SHELL_INC_UART_SHELL_H_ */
